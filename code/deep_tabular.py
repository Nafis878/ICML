#!/usr/bin/env python3
"""Deep tabular classifiers for the classification study (rev. 4 extension), PyTorch.

Runs on CPU, or on a CUDA GPU when one is available (Colab T4). Set ICML_DEVICE=cpu to force
the CPU. On the CPU the arithmetic is exactly that of the original CPU-only version; on a GPU
cuDNN/cuBLAS are put in deterministic mode, but GPU results are not bit-identical to CPU ones.

Two standard families from Gorishniy et al. (2021), "Revisiting Deep Learning Models for
Tabular Data" (NeurIPS):
  * TabResNet      Linear -> n residual blocks [BN -> Linear -> ReLU -> Dropout -> Linear ->
                   Dropout] -> BN -> ReLU -> Linear.
  * FTTransformer  feature tokenizer with one token per ORIGINAL feature (numeric column:
                   x_j W_j + b_j; the one-hot columns of a categorical feature share a token,
                   i.e. an embedding of its level; `groups` maps design columns to features),
                   a [CLS] token, pre-norm Transformer encoder layers, head on [CLS].
Both follow the sklearn API (fit / predict_proba). Inputs are standardised with training
statistics. Training: AdamW, binary cross-entropy, mini-batches, early stopping on an internal
10% stratified holdout of the TRAINING data (as sklearn's MLPClassifier does), so the study's
validation split stays reserved for model selection. Deterministic given the seed.
"""
import os

import numpy as np

if os.environ.get("ICML_DEVICE", "auto") != "cpu":
    os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")   # deterministic cuBLAS
import torch  # noqa: E402
from torch import nn  # noqa: E402

torch.set_num_threads(min(8, os.cpu_count() or 1))
DEVICE = torch.device("cuda" if torch.cuda.is_available()
                      and os.environ.get("ICML_DEVICE", "auto") != "cpu" else "cpu")
if DEVICE.type == "cuda":
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False


class _ResNet(nn.Module):
    def __init__(self, d_in, d, n_blocks, dropout):
        super().__init__()
        self.inp = nn.Linear(d_in, d)
        self.blocks = nn.ModuleList([nn.Sequential(
            nn.BatchNorm1d(d), nn.Linear(d, 2 * d), nn.ReLU(), nn.Dropout(dropout),
            nn.Linear(2 * d, d), nn.Dropout(dropout)) for _ in range(n_blocks)])
        self.head = nn.Sequential(nn.BatchNorm1d(d), nn.ReLU(), nn.Linear(d, 1))

    def forward(self, x):
        h = self.inp(x)
        for b in self.blocks:
            h = h + b(h)
        return self.head(h).squeeze(-1)


class _FTT(nn.Module):
    def __init__(self, d_in, d, n_layers, n_heads, dropout, groups=None):
        super().__init__()
        g = np.arange(d_in) if groups is None else np.asarray(groups)
        self.register_buffer("gidx", torch.as_tensor(g, dtype=torch.long))
        self.n_tok = int(g.max()) + 1
        # one-hot group matrix: the same group sum as index_add, as a matmul (deterministic on
        # CUDA, where index_add uses atomics); used only on the GPU
        G = np.zeros((self.n_tok, d_in), np.float32)
        G[g, np.arange(d_in)] = 1.0
        self.register_buffer("G", torch.from_numpy(G), persistent=False)
        self.w = nn.Parameter(torch.randn(d_in, d) / np.sqrt(d))
        self.b = nn.Parameter(torch.zeros(self.n_tok, d))
        self.cls = nn.Parameter(torch.randn(1, 1, d) / np.sqrt(d))
        layer = nn.TransformerEncoderLayer(d, n_heads, dim_feedforward=int(4 * d / 3),
                                           dropout=dropout, activation="gelu",
                                           batch_first=True, norm_first=True)
        self.enc = nn.TransformerEncoder(layer, n_layers, enable_nested_tensor=False)
        self.head = nn.Sequential(nn.LayerNorm(d), nn.ReLU(), nn.Linear(d, 1))

    def forward(self, x):
        # one token per ORIGINAL feature: the one-hot columns of a categorical feature share a
        # token (sum_j x_j W_j + b_g, an embedding of the active level), numeric columns get
        # their own; this is the FT-Transformer feature tokenizer
        if x.is_cuda:
            tok = torch.einsum("td,nde->nte", self.G, x.unsqueeze(-1) * self.w) + self.b
        else:
            tok = torch.zeros(len(x), self.n_tok, self.w.shape[1], dtype=x.dtype)
            tok = tok.index_add(1, self.gidx, x.unsqueeze(-1) * self.w) + self.b
        tok = torch.cat([self.cls.expand(len(x), -1, -1), tok], 1)
        return self.head(self.enc(tok)[:, 0]).squeeze(-1)


class _Base:
    lr, wd, batch, max_epochs, patience = 1e-3, 1e-5, 512, 40, 4

    def __init__(self, seed=0, groups=None, **cfg):
        self.seed, self.cfg, self.groups = seed, cfg, groups

    def _net(self, d_in):
        raise NotImplementedError

    def fit(self, X, y):
        X = np.asarray(X, np.float32)
        y = np.asarray(y, np.float32)
        self.mu, self.sd = X.mean(0), X.std(0) + 1e-6
        Z = (X - self.mu) / self.sd
        rng = np.random.default_rng(self.seed)
        hold = np.zeros(len(y), bool)
        for c in (0, 1):                                            # stratified 10% holdout
            idx = np.flatnonzero(y == c)
            hold[rng.choice(idx, max(1, int(round(0.1 * len(idx)))), replace=False)] = True
        torch.manual_seed(self.seed)
        net = self._net(Z.shape[1]).to(DEVICE)
        opt = torch.optim.AdamW(net.parameters(), lr=self.lr, weight_decay=self.wd)
        lossf = nn.BCEWithLogitsLoss()
        Xt, yt = torch.from_numpy(Z[~hold]).to(DEVICE), torch.from_numpy(y[~hold]).to(DEVICE)
        Xh, yh = torch.from_numpy(Z[hold]).to(DEVICE), torch.from_numpy(y[hold]).to(DEVICE)
        best, best_state, bad = np.inf, None, 0
        g = torch.Generator().manual_seed(self.seed)
        for ep in range(self.max_epochs):
            net.train()
            perm = torch.randperm(len(yt), generator=g)     # CPU generator: same order on any device
            for k in range(0, len(perm), self.batch):
                b = perm[k:k + self.batch].to(DEVICE)
                if len(b) < 2:
                    continue
                opt.zero_grad()
                lossf(net(Xt[b]), yt[b]).backward()
                opt.step()
            net.eval()
            with torch.no_grad():
                hl = float(lossf(self._logits(net, Xh), yh))
            if hl < best - 1e-5:
                best, bad = hl, 0
                best_state = {k: v.clone() for k, v in net.state_dict().items()}
            else:
                bad += 1
                if bad >= self.patience:
                    break
        net.load_state_dict(best_state)
        self.net_, self.epochs_ = net.eval(), ep + 1
        return self

    def _logits(self, net, Xt):
        c = 4096 if DEVICE.type == "cpu" else 1024     # GPU: bound the token tensor's memory
        return torch.cat([net(Xt[k:k + c]) for k in range(0, len(Xt), c)])

    def predict_proba(self, X):
        Z = torch.from_numpy(((np.asarray(X, np.float32) - self.mu) / self.sd).astype(np.float32))
        with torch.no_grad():
            p = torch.sigmoid(self._logits(self.net_, Z.to(DEVICE))).cpu().numpy().astype(float)
        return np.column_stack([1 - p, p])


class TabResNet(_Base):
    def _net(self, d_in):
        c = self.cfg
        return _ResNet(d_in, c["d"], c["blocks"], c["dropout"])


class FTTransformer(_Base):
    max_epochs, batch = 25, 512
    lr, wd = 3e-4, 1e-5

    def _net(self, d_in):
        c = self.cfg
        if self.groups is not None:
            assert len(self.groups) == d_in, "one group id per design column"
        return _FTT(d_in, c["d_token"], c["layers"], c.get("heads", 4), c.get("dropout", 0.1),
                    groups=self.groups)
