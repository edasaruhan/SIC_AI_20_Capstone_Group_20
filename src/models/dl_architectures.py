"""Deep learning architectures for 1h..72h probabilistic carbon intensity forecasting.

1. CNNLSTMForecaster (inspired by CarbonCast, Maji et al., 2022):
   Multi-scale 1D convolutional encoder -> LSTM encoder -> future-conditioned LSTM decoder
   -> quantile output head (P10, P50, P90).

2. TemporalFusionTransformer (Lim et al., 2021):
   Separate past & known-future Variable Selection Networks (VSN) -> LSTM seq2seq
   encoder-decoder -> Gated Skip + LayerNorm -> Interpretable Multi-Head Attention
   -> Position-wise Gated Residual Network (GRN) -> quantile output head (P10, P50, P90).
"""

from __future__ import annotations

import torch
import torch.nn as nn
import torch.nn.functional as F


class MultiQuantileLoss(nn.Module):
    """Combined Pinball (quantile) loss over P10, P50, P90 across all 72 horizons."""

    def __init__(self, quantiles: tuple[float, ...] = (0.1, 0.5, 0.9)) -> None:
        super().__init__()
        self.register_buffer("quantiles", torch.tensor(quantiles, dtype=torch.float32))

    def forward(self, preds: torch.Tensor, target: torch.Tensor) -> torch.Tensor:
        # preds: (B, H, Q), target: (B, H)
        errors = target.unsqueeze(-1) - preds
        q = self.quantiles.view(1, 1, -1)
        loss = torch.maximum(q * errors, (q - 1.0) * errors)
        return loss.mean()


class CNNLSTMForecaster(nn.Module):
    """CarbonCast-style multi-scale 1D-CNN + Encoder-Decoder LSTM with quantile outputs."""

    def __init__(
        self,
        past_dim: int,
        future_dim: int,
        hidden_size: int = 96,
        num_layers: int = 2,
        dropout: float = 0.2,
        num_quantiles: int = 3,
    ) -> None:
        super().__init__()
        half = hidden_size // 2
        self.conv_short = nn.Conv1d(past_dim, half, kernel_size=3, padding=1)
        self.conv_daily = nn.Conv1d(past_dim, half, kernel_size=7, padding=3)
        self.conv_norm = nn.LayerNorm(hidden_size)
        self.conv_drop = nn.Dropout(dropout)

        self.encoder_lstm = nn.LSTM(
            input_size=hidden_size,
            hidden_size=hidden_size,
            num_layers=num_layers,
            batch_first=True,
            dropout=dropout if num_layers > 1 else 0.0,
        )

        self.future_proj = nn.Sequential(
            nn.Linear(future_dim, hidden_size),
            nn.GELU(),
            nn.Dropout(dropout),
        )
        self.decoder_lstm = nn.LSTM(
            input_size=hidden_size,
            hidden_size=hidden_size,
            num_layers=num_layers,
            batch_first=True,
            dropout=dropout if num_layers > 1 else 0.0,
        )
        self.head = nn.Sequential(
            nn.LayerNorm(hidden_size * 2),
            nn.Linear(hidden_size * 2, hidden_size),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_size, num_quantiles),
        )

    def forward(self, x_past: torch.Tensor, x_future: torch.Tensor) -> torch.Tensor:
        # x_past: (B, L, P), x_future: (B, H, F)
        xp_t = x_past.transpose(1, 2)
        c = torch.cat([F.gelu(self.conv_short(xp_t)), F.gelu(self.conv_daily(xp_t))], dim=1)
        c = self.conv_drop(self.conv_norm(c.transpose(1, 2)))

        _, (h_n, c_n) = self.encoder_lstm(c)
        fut_emb = self.future_proj(x_future)
        dec_out, _ = self.decoder_lstm(fut_emb, (h_n, c_n))

        # Concatenate LSTM decoder hidden state with direct future-weather projection
        combined = torch.cat([dec_out, fut_emb], dim=-1)
        return self.head(combined)


class GatedResidualNetwork(nn.Module):
    """GRN block from Lim et al. (2021): Linear -> ELU -> Linear -> Dropout -> GLU + Residual."""

    def __init__(
        self,
        input_dim: int,
        hidden_dim: int,
        output_dim: int | None = None,
        dropout: float = 0.15,
    ) -> None:
        super().__init__()
        output_dim = output_dim or input_dim
        self.fc1 = nn.Linear(input_dim, hidden_dim)
        self.fc2 = nn.Linear(hidden_dim, output_dim * 2)
        self.dropout = nn.Dropout(dropout)
        self.skip = nn.Linear(input_dim, output_dim) if input_dim != output_dim else nn.Identity()
        self.norm = nn.LayerNorm(output_dim)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        h = F.elu(self.fc1(x))
        h = self.dropout(self.fc2(h))
        val, gate = h.chunk(2, dim=-1)
        gated = val * torch.sigmoid(gate)
        return self.norm(self.skip(x) + gated)


class VariableSelectionNetwork(nn.Module):
    """Per-timestep soft variable selection over D scalar features -> d_model embedding."""

    def __init__(self, num_vars: int, d_model: int, dropout: float = 0.15) -> None:
        super().__init__()
        self.num_vars = num_vars
        self.d_model = d_model
        # Independent linear projection per variable (vectorized)
        self.var_weights = nn.Parameter(torch.randn(num_vars, d_model) * 0.05)
        self.var_bias = nn.Parameter(torch.zeros(num_vars, d_model))
        self.var_grn = GatedResidualNetwork(d_model, d_model, d_model, dropout=dropout)
        self.selector = GatedResidualNetwork(num_vars, d_model, num_vars, dropout=dropout)

    def forward(self, x: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        # x: (B, T, V)
        # Transformed variable embeddings: (B, T, V, d_model)
        v_emb = x.unsqueeze(-1) * self.var_weights.view(1, 1, self.num_vars, self.d_model)
        v_emb = v_emb + self.var_bias.view(1, 1, self.num_vars, self.d_model)
        v_emb = self.var_grn(v_emb)

        weights = F.softmax(self.selector(x), dim=-1)  # (B, T, V)
        selected = (v_emb * weights.unsqueeze(-1)).sum(dim=2)  # (B, T, d_model)
        return selected, weights


class TemporalFusionTransformer(nn.Module):
    """Clean native PyTorch Temporal Fusion Transformer for 1h..72h quantile forecasting."""

    def __init__(
        self,
        past_dim: int,
        future_dim: int,
        d_model: int = 64,
        n_heads: int = 4,
        num_lstm_layers: int = 2,
        dropout: float = 0.15,
        num_quantiles: int = 3,
    ) -> None:
        super().__init__()
        self.past_vsn = VariableSelectionNetwork(past_dim, d_model, dropout=dropout)
        self.future_vsn = VariableSelectionNetwork(future_dim, d_model, dropout=dropout)

        self.encoder_lstm = nn.LSTM(
            d_model,
            d_model,
            num_layers=num_lstm_layers,
            batch_first=True,
            dropout=dropout if num_lstm_layers > 1 else 0.0,
        )
        self.decoder_lstm = nn.LSTM(
            d_model,
            d_model,
            num_layers=num_lstm_layers,
            batch_first=True,
            dropout=dropout if num_lstm_layers > 1 else 0.0,
        )

        self.lstm_gate = nn.Linear(d_model, d_model * 2)
        self.lstm_norm = nn.LayerNorm(d_model)

        self.attn = nn.MultiheadAttention(d_model, num_heads=n_heads, dropout=dropout, batch_first=True)
        self.attn_gate = nn.Linear(d_model, d_model * 2)
        self.attn_norm = nn.LayerNorm(d_model)

        self.pos_ffn = GatedResidualNetwork(d_model, d_model * 2, d_model, dropout=dropout)
        self.final_norm = nn.LayerNorm(d_model)
        self.quantile_head = nn.Linear(d_model, num_quantiles)

    @staticmethod
    def _glu_skip(residual: torch.Tensor, x: torch.Tensor, gate_layer: nn.Linear, norm: nn.LayerNorm) -> torch.Tensor:
        val, gate = gate_layer(x).chunk(2, dim=-1)
        return norm(residual + val * torch.sigmoid(gate))

    def forward(
        self,
        x_past: torch.Tensor,
        x_future: torch.Tensor,
        return_interpretability: bool = False,
    ) -> torch.Tensor | tuple[torch.Tensor, dict[str, torch.Tensor]]:
        past_sel, past_w = self.past_vsn(x_past)        # (B, L, d), (B, L, P)
        fut_sel, fut_w = self.future_vsn(x_future)      # (B, H, d), (B, H, F)

        enc_out, (h_n, c_n) = self.encoder_lstm(past_sel)
        dec_out, _ = self.decoder_lstm(fut_sel, (h_n, c_n))

        # Gated skip connection around LSTM seq2seq
        temporal_in = torch.cat([past_sel, fut_sel], dim=1)
        temporal_lstm = torch.cat([enc_out, dec_out], dim=1)
        temporal = self._glu_skip(temporal_in, temporal_lstm, self.lstm_gate, self.lstm_norm)

        # Decoder horizon queries attend over full history + known future (L + H)
        horizon_len = x_future.size(1)
        queries = temporal[:, -horizon_len:, :]
        attn_out, attn_weights = self.attn(queries, temporal, temporal, need_weights=True)
        enriched = self._glu_skip(queries, attn_out, self.attn_gate, self.attn_norm)

        # Position-wise feed-forward GRN + skip from temporal decoder
        out = self.final_norm(queries + self.pos_ffn(enriched))
        preds = self.quantile_head(out)  # (B, H, Q)

        if return_interpretability:
            return preds, {
                "past_var_weights": past_w,
                "future_var_weights": fut_w,
                "attn_weights": attn_weights,
            }
        return preds
