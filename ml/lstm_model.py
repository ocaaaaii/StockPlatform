"""
LSTM 區間預測模型 (PyTorch)
============================
* 預測 next-N-day 收盤價（迴歸）
* 若 PyTorch 沒裝就在 fit 時報錯，HAS_TORCH 旗標可給 UI 偵測

特徵設計：
    輸入序列 = 過去 lookback 天的 [Close 標準化, 技術指標數個欄位]
    輸出     = 下一日 / 下 N 日的相對報酬 (%)
"""

from __future__ import annotations

from typing import Any, Optional

import numpy as np
import pandas as pd

from .base import BaseModel


# ---- 條件式 import (沒裝 PyTorch 也讓檔案能 import) ----
try:
    import torch
    import torch.nn as nn
    HAS_TORCH = True
except ImportError:
    torch = None  # type: ignore
    nn = None  # type: ignore
    HAS_TORCH = False


if HAS_TORCH:
    class _LSTMNet(nn.Module):
        def __init__(self, n_features: int, hidden_size: int = 32, num_layers: int = 2):
            super().__init__()
            self.lstm = nn.LSTM(
                input_size=n_features,
                hidden_size=hidden_size,
                num_layers=num_layers,
                batch_first=True,
                dropout=0.1 if num_layers > 1 else 0.0,
            )
            self.fc = nn.Linear(hidden_size, 1)

        def forward(self, x):
            out, _ = self.lstm(x)
            last = out[:, -1, :]
            return self.fc(last).squeeze(-1)
else:
    _LSTMNet = None  # type: ignore


class LSTMModel(BaseModel):
    """PyTorch LSTM 迴歸模型 — 預測未來 N 日報酬率 (%)。"""

    name = "LSTM (PyTorch)"
    task = "regression"

    DEFAULTS = {
        "lookback": 30,
        "hidden_size": 32,
        "num_layers": 2,
        "lr": 0.005,
        "epochs": 40,
        "batch_size": 32,
    }

    def __init__(self, **params: Any) -> None:
        merged = {**self.DEFAULTS, **params}
        super().__init__(**merged)
        self._model = None
        self._x_mean: Optional[np.ndarray] = None
        self._x_std: Optional[np.ndarray] = None

    # ------------------------------------------------------------------
    def _check_torch(self):
        if not HAS_TORCH:
            raise RuntimeError(
                "需要 PyTorch 才能使用 LSTM 模型。請執行：pip install torch"
            )

    def _make_sequences(self, X_arr: np.ndarray, y_arr: np.ndarray, lookback: int):
        """轉成 (samples, lookback, n_features) 與 (samples,) 的張量。"""
        sequences, targets = [], []
        for i in range(lookback, len(X_arr)):
            sequences.append(X_arr[i - lookback:i])
            targets.append(y_arr[i])
        return np.asarray(sequences, dtype=np.float32), np.asarray(targets, dtype=np.float32)

    # ------------------------------------------------------------------
    def fit(self, X: pd.DataFrame, y: pd.Series) -> None:
        self._check_torch()
        self.feature_cols = list(X.columns)
        X_arr = X.values.astype(np.float32)
        y_arr = y.values.astype(np.float32)

        # 標準化
        self._x_mean = X_arr.mean(axis=0)
        self._x_std = X_arr.std(axis=0) + 1e-8
        X_norm = (X_arr - self._x_mean) / self._x_std

        lookback = int(self.params["lookback"])
        seq, tgt = self._make_sequences(X_norm, y_arr, lookback)

        if len(seq) < 10:
            raise RuntimeError(f"資料太少 — 序列只有 {len(seq)} 筆，至少需要 10 筆")

        seq_t = torch.from_numpy(seq)
        tgt_t = torch.from_numpy(tgt)

        self._model = _LSTMNet(
            n_features=X_arr.shape[1],
            hidden_size=int(self.params["hidden_size"]),
            num_layers=int(self.params["num_layers"]),
        )
        optimizer = torch.optim.Adam(self._model.parameters(), lr=float(self.params["lr"]))
        loss_fn = nn.MSELoss()

        bs = int(self.params["batch_size"])
        epochs = int(self.params["epochs"])
        n = len(seq_t)

        self._model.train()
        for epoch in range(epochs):
            # 簡單 mini-batch
            perm = torch.randperm(n)
            total_loss = 0.0
            for i in range(0, n, bs):
                idx = perm[i:i + bs]
                xb, yb = seq_t[idx], tgt_t[idx]
                pred = self._model(xb)
                loss = loss_fn(pred, yb)
                optimizer.zero_grad()
                loss.backward()
                optimizer.step()
                total_loss += loss.item() * len(idx)
        self._fitted = True

    # ------------------------------------------------------------------
    def predict(self, X: pd.DataFrame) -> np.ndarray:
        self._check_torch()
        if not self._fitted or self._model is None:
            raise RuntimeError("model not fitted")

        X_arr = X[self.feature_cols].values.astype(np.float32)
        X_norm = (X_arr - self._x_mean) / self._x_std

        lookback = int(self.params["lookback"])
        preds = np.full(len(X_arr), np.nan, dtype=np.float32)
        self._model.eval()
        with torch.no_grad():
            for i in range(lookback, len(X_arr)):
                seq = X_norm[i - lookback:i]
                tensor = torch.from_numpy(seq).unsqueeze(0)  # (1, lb, F)
                preds[i] = self._model(tensor).item()
        return preds
