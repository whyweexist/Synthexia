# streamlit_app.py
# Trustless Synthetic Data Marketplace (RAGen demo, Transformer-based MoE generator)
#
# Features:
# - Spec2Data request engine
# - Light RAG over small reference datasets
# - Mixture-of-Experts Transformer generator (RAGen) conditioned on retrieved stats
# - Off-chain ML-based quality verifier before escrow payment
# - Adaptive fingerprinting
# - Tiered pricing, EMI-style payments, dataset bounties
# - Proper logging (file + on-screen viewer)
# - "How this dataset was generated" explanation

import re
import hashlib
import logging

import numpy as np
import pandas as pd
import streamlit as st

import torch
from torch import nn, optim
from torch.utils.data import DataLoader, TensorDataset

from sklearn.datasets import load_iris, load_wine, load_diabetes
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score
from sklearn.decomposition import PCA


# ----------------------------
# Logging setup
# ----------------------------

def setup_logger():
    """Configure logger for file + in-memory Streamlit display."""
    logger = logging.getLogger("ragen")
    logger.setLevel(logging.INFO)

    if not logger.handlers:
        formatter = logging.Formatter(
            fmt="%(asctime)s | %(levelname)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )

        # File handler
        fh = logging.FileHandler("ragen.log")
        fh.setLevel(logging.INFO)
        fh.setFormatter(formatter)
        logger.addHandler(fh)

        # Streamlit in-memory handler
        class StreamlitHandler(logging.Handler):
            def emit(self, record):
                msg = self.format(record)
                if "log_records" not in st.session_state:
                    st.session_state.log_records = []
                st.session_state.log_records.append(msg)
                # keep last 500 lines
                st.session_state.log_records = st.session_state.log_records[-500:]

        sh = StreamlitHandler()
        sh.setLevel(logging.INFO)
        sh.setFormatter(formatter)
        logger.addHandler(sh)

    return logger


# ----------------------------
# Reference data + light RAG
# ----------------------------

REF_META = {
    "iris": {
        "loader": load_iris,
        "description": "flower iris biology sepal petal length width species classification",
    },
    "wine": {
        "loader": load_wine,
        "description": "wine chemistry alcohol phenols quality red white classification",
    },
    "diabetes": {
        "loader": load_diabetes,
        "description": "diabetes medical health disease progression regression clinical",
    },
}


def get_reference_dataset(name: str):
    meta = REF_META[name]
    bunch = meta["loader"]()
    X = bunch["data"].astype(np.float32)
    feature_names = bunch["feature_names"]
    desc = meta["description"]
    return X, feature_names, desc


def rag_rank_datasets(spec_text: str):
    """Very light RAG: Jaccard similarity between spec and dataset descriptions."""
    logger = logging.getLogger("ragen")

    tokens = set(re.findall(r"\w+", spec_text.lower()))
    scores = {}
    for name, meta in REF_META.items():
        desc_tokens = set(meta["description"].split())
        if tokens:
            score = len(tokens & desc_tokens) / len(tokens | desc_tokens)
        else:
            score = 0.0
        scores[name] = score

    if max(scores.values()) == 0.0:
        scores = {k: 1.0 / len(scores) for k in scores}

    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    top_name = ranked[0][0]

    logger.info(
        f"RAG ranking for spec='{spec_text[:80]}...' -> "
        f"top={top_name}, scores={{{', '.join(f'{k}:{v:.3f}' for k,v in scores.items())}}}"
    )

    return top_name, scores, ranked


def build_spec_vector(scores: dict, rows: int, features: int, tier_max_rows: int):
    order = list(REF_META.keys())
    rels = [scores.get(name, 0.0) for name in order]
    rows_norm = min(1.0, rows / float(max(1, tier_max_rows)))
    feat_norm = min(1.0, features / 13.0)  # 13 == max features across our tiny refs
    vec = np.array(rels + [rows_norm, feat_norm], dtype=np.float32)
    return vec


def compute_gating_weight(spec_vec: np.ndarray):
    """Heuristic expert weight from spec vector (uses RAG relevance)."""
    num_refs = len(REF_META)
    rel_part = spec_vec[:num_refs]
    if rel_part.sum() == 0:
        rel_score = 0.5
    else:
        rel_score = float(rel_part.max())  # [0..1]

    # Map relevance [0..1] to weight [0.5..0.9]
    w1 = 0.5 + 0.4 * rel_score
    w1 = float(max(0.1, min(0.9, w1)))
    return w1


# ----------------------------
# Transformer-based MoE Generator (RAGen)
# ----------------------------

class TransformerExpert(nn.Module):
    """
    Transformer expert:
    - Treats each feature as a token.
    - Each token gets the same global latent z and condition vector.
    - Transformer encoder models interactions between synthetic features.
    """

    def __init__(
        self,
        noise_dim: int,
        cond_dim: int,
        out_dim: int,
        d_model: int = 64,
        n_heads: int = 4,
        num_layers: int = 2,
        ff_dim: int = 128,
    ):
        super().__init__()
        self.out_dim = out_dim
        self.noise_dim = noise_dim
        self.cond_dim = cond_dim
        self.d_model = d_model

        self.input_proj = nn.Linear(noise_dim + cond_dim, d_model)

        encoder_layer = nn.TransformerEncoderLayer(
            d_model=d_model,
            nhead=n_heads,
            dim_feedforward=ff_dim,
            dropout=0.0,
            batch_first=True,
        )
        self.encoder = nn.TransformerEncoder(encoder_layer, num_layers=num_layers)

        self.head = nn.Linear(d_model, 1)
        self.pos_emb = nn.Parameter(torch.randn(1, out_dim, d_model))

    def forward(self, z, cond):
        """
        z: [B, noise_dim]
        cond: [B, cond_dim]
        Returns: [B, out_dim] (synthetic features)
        """
        B = z.size(0)
        # replicate latent and cond across feature tokens
        z_seq = z.unsqueeze(1).repeat(1, self.out_dim, 1)      # [B, out_dim, noise_dim]
        cond_seq = cond.unsqueeze(1).repeat(1, self.out_dim, 1)  # [B, out_dim, cond_dim]
        inp = torch.cat([z_seq, cond_seq], dim=-1)             # [B, out_dim, noise_dim+cond_dim]

        x = self.input_proj(inp)                               # [B, out_dim, d_model]
        x = x + self.pos_emb[:, : self.out_dim, :]             # positional encoding
        x = self.encoder(x)                                    # [B, out_dim, d_model]
        out = self.head(x).squeeze(-1)                         # [B, out_dim]
        return out


class TransformerMoEGenerator(nn.Module):
    """
    Mixture-of-experts Transformer generator:
    - 2 Transformer experts.
    - Gating weight w1 decides interpolation between experts.
    """

    def __init__(
        self,
        noise_dim: int,
        cond_dim: int,
        out_dim: int,
        d_model: int = 64,
        n_heads: int = 4,
        num_layers: int = 2,
        ff_dim: int = 128,
    ):
        super().__init__()
        self.expert1 = TransformerExpert(
            noise_dim, cond_dim, out_dim, d_model, n_heads, num_layers, ff_dim
        )
        self.expert2 = TransformerExpert(
            noise_dim, cond_dim, out_dim, d_model, n_heads, num_layers, ff_dim
        )
        self.out_dim = out_dim
        self.noise_dim = noise_dim
        self.cond_dim = cond_dim
        self.d_model = d_model
        self.n_heads = n_heads
        self.num_layers = num_layers
        self.ff_dim = ff_dim

    def forward(self, z, cond, w1: float = 0.5, return_experts: bool = False):
        """
        z: [B, noise_dim]
        cond: [B, cond_dim]
        """
        out1 = self.expert1(z, cond)
        out2 = self.expert2(z, cond)
        mixed = w1 * out1 + (1.0 - w1) * out2
        if return_experts:
            return mixed, out1, out2
        return mixed


class Discriminator(nn.Module):
    """Simple MLP discriminator over tabular numeric data."""

    def __init__(self, in_dim: int, hidden_dim: int = 64):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(in_dim, hidden_dim),
            nn.LeakyReLU(0.2),
            nn.Linear(hidden_dim, hidden_dim),
            nn.LeakyReLU(0.2),
            nn.Linear(hidden_dim, 1),
            nn.Sigmoid(),
        )

    def forward(self, x):
        return self.net(x)


def train_ragen(
    real_data: np.ndarray,
    spec_vec: np.ndarray,
    device: torch.device,
    epochs: int = 200,
    batch_size: int = 64,
    noise_dim: int = 16,
    d_model: int = 64,
    n_heads: int = 4,
    num_layers: int = 2,
    ff_dim: int = 128,
):
    """Train Transformer-based mixture-of-experts GAN (RAGen) on reference data."""
    logger = logging.getLogger("ragen")

    scaler = StandardScaler()
    real_scaled = scaler.fit_transform(real_data)
    real_tensor = torch.tensor(real_scaled, dtype=torch.float32).to(device)
    dataset = TensorDataset(real_tensor)
    loader = DataLoader(
        dataset,
        batch_size=min(batch_size, len(dataset)),
        shuffle=True,
        drop_last=False,
    )

    d_dim = real_data.shape[1]

    # Condition vector: per-feature mean & std in latent space (RAG from real data)
    means = real_scaled.mean(axis=0)
    stds = real_scaled.std(axis=0) + 1e-6
    cond_stats = np.concatenate([means, stds]).astype(np.float32)
    cond_stats = np.nan_to_num(cond_stats, nan=0.0, posinf=0.0, neginf=0.0)
    cond_tensor_single = torch.tensor(cond_stats, dtype=torch.float32, device=device)
    cond_dim = cond_tensor_single.shape[0]

    # Gating weight from spec (light MoE control)
    w1 = compute_gating_weight(spec_vec)

    logger.info(
        f"Starting RAGen training | samples={real_data.shape[0]}, features={d_dim}, "
        f"cond_dim={cond_dim}, epochs={epochs}, noise_dim={noise_dim}, "
        f"d_model={d_model}, n_heads={n_heads}, num_layers={num_layers}, w1={w1:.3f}"
    )

    gen = TransformerMoEGenerator(
        noise_dim, cond_dim, d_dim, d_model, n_heads, num_layers, ff_dim
    ).to(device)
    disc = Discriminator(d_dim).to(device)

    optG = optim.Adam(gen.parameters(), lr=0.001, betas=(0.5, 0.999))
    optD = optim.Adam(disc.parameters(), lr=0.001, betas=(0.5, 0.999))
    criterion = nn.BCELoss()

    gen.train()
    disc.train()

    for epoch in range(epochs):
        for (real_batch,) in loader:
            b = real_batch.size(0)
            real_labels = torch.ones(b, 1, device=device)
            fake_labels = torch.zeros(b, 1, device=device)

            # ---- Train discriminator ----
            disc.zero_grad()
            out_real = disc(real_batch)
            lossD_real = criterion(out_real, real_labels)

            z = torch.randn(b, noise_dim, device=device)
            cond = cond_tensor_single.unsqueeze(0).repeat(b, 1)
            fake = gen(z, cond, w1=w1).detach()
            out_fake = disc(fake)
            lossD_fake = criterion(out_fake, fake_labels)

            lossD = lossD_real + lossD_fake
            lossD.backward()
            optD.step()

            # ---- Train generator (both experts) ----
            gen.zero_grad()
            z = torch.randn(b, noise_dim, device=device)
            cond = cond_tensor_single.unsqueeze(0).repeat(b, 1)
            fake = gen(z, cond, w1=w1)
            out_fake = disc(fake)
            lossG = criterion(out_fake, real_labels)
            lossG.backward()
            optG.step()

        if (epoch + 1) % max(1, epochs // 5) == 0:
            logger.info(
                f"RAGen training progress: epoch {epoch+1}/{epochs} | "
                f"lossD={lossD.item():.4f}, lossG={lossG.item():.4f}"
            )

    logger.info("RAGen training completed.")

    return {
        "generator": gen,
        "discriminator": disc,
        "scaler": scaler,
        "cond_stats": cond_stats,
        "w1": w1,
        "noise_dim": noise_dim,
        "arch": {
            "d_model": d_model,
            "n_heads": n_heads,
            "num_layers": num_layers,
            "ff_dim": ff_dim,
        },
    }


def generate_synthetic(model_dict, n_rows: int, device: torch.device, seed: int = 42):
    logger = logging.getLogger("ragen")

    gen = model_dict["generator"].to(device)
    scaler = model_dict["scaler"]
    cond_stats = model_dict["cond_stats"]
    w1 = model_dict["w1"]
    noise_dim = model_dict["noise_dim"]

    gen.eval()
    np.random.seed(seed)
    torch.manual_seed(seed)

    cond_tensor_single = torch.tensor(cond_stats, dtype=torch.float32, device=device)

    logger.info(
        f"Generating synthetic data | rows={n_rows}, noise_dim={noise_dim}, w1={w1:.3f}, seed={seed}"
    )

    batch_size = 256
    rows_left = n_rows
    out_list = []
    with torch.no_grad():
        while rows_left > 0:
            b = min(batch_size, rows_left)
            z = torch.randn(b, noise_dim, device=device)
            cond = cond_tensor_single.unsqueeze(0).repeat(b, 1)
            fake = gen(z, cond, w1=w1)
            out_list.append(fake.cpu().numpy())
            rows_left -= b

    syn_scaled = np.vstack(out_list)
    syn_data = scaler.inverse_transform(syn_scaled)
    return syn_data


# ----------------------------
# Off-chain ML verifier
# ----------------------------

def verify_quality(real_data: np.ndarray, synthetic_data: np.ndarray):
    """Quality verifier:
    - Adversarial classifier: real vs synthetic (AUC ~0.5 is good)
    - Histogram distance per feature
    """
    logger = logging.getLogger("ragen")

    X = np.vstack([real_data, synthetic_data])
    y = np.concatenate(
        [np.ones(len(real_data), dtype=int), np.zeros(len(synthetic_data), dtype=int)]
    )

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    # Simple train/test split
    n = X_scaled.shape[0]
    split = int(0.7 * n)
    X_train, X_test = X_scaled[:split], X_scaled[split:]
    y_train, y_test = y[:split], y[split:]

    clf = RandomForestClassifier(n_estimators=60, random_state=42)
    clf.fit(X_train, y_train)
    probas = clf.predict_proba(X_test)[:, 1]
    auc = roc_auc_score(y_test, probas)

    # Histogram-based per-feature distance (approximate KS)
    feature_dists = []
    for j in range(real_data.shape[1]):
        r = real_data[:, j]
        s = synthetic_data[:, j]
        lo = float(min(r.min(), s.min()))
        hi = float(max(r.max(), s.max()))
        if hi == lo:
            feature_dists.append(0.0)
            continue
        hist_r, _ = np.histogram(r, bins=32, range=(lo, hi), density=True)
        hist_s, _ = np.histogram(s, bins=32, range=(lo, hi), density=True)
        diff = np.mean(np.abs(hist_r - hist_s))  # 0 good, >0 worse
        feature_dists.append(float(diff))

    mean_hist_dist = float(np.mean(feature_dists))

    # Map AUC -> adversarial score
    auc_distance = abs(auc - 0.5) * 2.0  # [0..1]
    adversarial_score = 1.0 - auc_distance  # 1 best

    # Map histogram distance -> distribution score
    dist_score = max(0.0, 1.0 - mean_hist_dist * 5.0)  # heuristic scaling

    quality = max(0.0, min(1.0, 0.6 * adversarial_score + 0.4 * dist_score))
    details = {
        "auc_real_vs_synth": float(auc),
        "mean_hist_distance": mean_hist_dist,
        "adversarial_score": float(adversarial_score),
        "distribution_score": float(dist_score),
        "feature_hist_distances": feature_dists,
    }

    logger.info(
        f"Verifier results | quality={quality:.3f}, auc={auc:.3f}, "
        f"mean_hist_distance={mean_hist_dist:.4f}"
    )
    return float(quality), details


# ----------------------------
# Adaptive fingerprinting
# ----------------------------

def compute_fingerprint(
    data: np.ndarray,
    cond_stats: np.ndarray,
    w1: float,
):
    """Latent-like embedding + distributional hash."""
    logger = logging.getLogger("ragen")

    scaler = StandardScaler()
    data_scaled = scaler.fit_transform(data)

    n_components = min(3, data.shape[1])
    if n_components >= 1:
        pca = PCA(n_components=n_components, random_state=42)
        emb = pca.fit_transform(data_scaled)
        latent = emb.mean(axis=0)
    else:
        latent = np.array([0.0], dtype=np.float32)

    # Distributional hash from histograms + some generator metadata
    sig = []
    for j in range(data.shape[1]):
        col = data[:, j]
        lo, hi = float(col.min()), float(col.max())
        if hi == lo:
            hi = lo + 1.0
        hist, _ = np.histogram(col, bins=16, range=(lo, hi), density=True)
        sig.extend(hist.tolist())

    meta_vec = np.concatenate([
        latent.astype(np.float32),
        np.array([w1], dtype=np.float32),
        cond_stats[: min(len(cond_stats), 8)].astype(np.float32),
    ])
    sig.extend(meta_vec.tolist())
    sig_str = ",".join(f"{x:.6f}" for x in sig)
    digest = hashlib.sha256(sig_str.encode("utf-8")).hexdigest()

    logger.info(f"Computed fingerprint | latent_dim={len(latent)}, hash={digest[:12]}...")

    return latent.astype(float), digest


# ----------------------------
# Pricing / Escrow / Feedback
# ----------------------------

TIER_CONFIG = {
    "Basic": {"max_rows": 500, "unit_price": 0.01},
    "Pro": {"max_rows": 2000, "unit_price": 0.008},
    "Enterprise": {"max_rows": 10000, "unit_price": 0.005},
}


def compute_price(tier: str, n_rows: int) -> float:
    cfg = TIER_CONFIG[tier]
    return round(cfg["unit_price"] * n_rows, 4)


def init_state():
    if "buyer_balance" not in st.session_state:
        st.session_state.buyer_balance = 200.0
    if "provider_balance" not in st.session_state:
        st.session_state.provider_balance = 0.0
    if "protocol_treasury" not in st.session_state:
        st.session_state.protocol_treasury = 500.0
    if "escrow_balance" not in st.session_state:
        st.session_state.escrow_balance = 0.0
    if "current_spec" not in st.session_state:
        st.session_state.current_spec = None
    if "trained_model" not in st.session_state:
        st.session_state.trained_model = None
    if "synthetic_data" not in st.session_state:
        st.session_state.synthetic_data = None
    if "last_quality" not in st.session_state:
        st.session_state.last_quality = None
    if "last_details" not in st.session_state:
        st.session_state.last_details = None
    if "ratings" not in st.session_state:
        st.session_state.ratings = []
    if "feedback_factor" not in st.session_state:
        st.session_state.feedback_factor = 1.0
    if "log_records" not in st.session_state:
        st.session_state.log_records = []
    if "generation_meta" not in st.session_state:
        st.session_state.generation_meta = None


def handle_escrow_settlement(quality: float, threshold: float, bounty: float):
    logger = logging.getLogger("ragen")
    spec = st.session_state.current_spec
    if spec is None:
        return

    if spec.get("escrow_settled", False):
        return

    upfront = spec["upfront_locked"]

    if quality >= threshold:
        # Release escrow to provider
        st.session_state.escrow_balance -= upfront
        st.session_state.provider_balance += upfront
        spec["status"] = "released"

        # High quality bounty from protocol treasury
        if quality >= 0.9 and bounty > 0 and st.session_state.protocol_treasury >= bounty:
            st.session_state.protocol_treasury -= bounty
            st.session_state.provider_balance += bounty
            spec["bounty_paid"] = bounty
        else:
            spec["bounty_paid"] = 0.0

        logger.info(
            f"Escrow released to provider | quality={quality:.3f}, upfront={upfront:.4f}, "
            f"bounty_paid={spec['bounty_paid']:.4f}"
        )
    else:
        # Refund buyer
        st.session_state.escrow_balance -= upfront
        st.session_state.buyer_balance += upfront
        spec["status"] = "refunded"
        spec["bounty_paid"] = 0.0

        logger.info(
            f"Escrow refunded to buyer | quality={quality:.3f}, upfront={upfront:.4f}"
        )

    spec["escrow_settled"] = True


def update_feedback(rating: int):
    logger = logging.getLogger("ragen")

    st.session_state.ratings.append(rating)
    avg = float(np.mean(st.session_state.ratings))
    # Adjust training epochs around base based on feedback (±20%)
    st.session_state.feedback_factor = 1.0 + (avg - 3.0) / 10.0
    logger.info(
        f"Feedback received | rating={rating}, avg_rating={avg:.2f}, "
        f"feedback_factor={st.session_state.feedback_factor:.3f}"
    )


# ----------------------------
# Streamlit UI
# ----------------------------

def main():
    st.set_page_config(page_title="RAGen Trustless Synthetic Data", layout="wide")
    logger = setup_logger()
    init_state()
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    logger.info("=== Streamlit app run ===")

    st.title("Adaptive Synthetic Data Marketplace (RAGen Prototype)")
    st.caption(
        "Transformer-based mixture-of-experts GAN conditioned on retrieved reference data, "
        "with automatic ML-based quality verification before payment release."
    )

    # ---- Sidebar: pricing & balances ----
    with st.sidebar:
        st.subheader("Trading & Pricing")
        tier = st.selectbox("Pricing tier", list(TIER_CONFIG.keys()))
        tier_cfg = TIER_CONFIG[tier]
        emi_months = st.selectbox(
            "Payment mode (EMI-style)",
            [1, 3, 6],
            format_func=lambda x: "Pay full now" if x == 1 else f"{x} installments (simulated)",
        )
        bounty = st.slider(
            "Dataset bounty (paid by protocol if quality ≥ 0.9)", 0.0, 50.0, 10.0, 1.0
        )

        st.markdown("---")
        st.subheader("Wallets")
        colb1, colb2 = st.columns(2)
        with colb1:
            st.metric("Buyer balance", f"{st.session_state.buyer_balance:.2f} TOK")
            st.metric("Protocol treasury", f"{st.session_state.protocol_treasury:.2f} TOK")
        with colb2:
            st.metric("Provider balance", f"{st.session_state.provider_balance:.2f} TOK")
            st.metric("In escrow", f"{st.session_state.escrow_balance:.2f} TOK")

    # ---- Step 1: Spec2Data request & RAG ranking ----
    st.header("1. Spec2Data Request Engine + Light RAG")

    default_spec = (
        "Need synthetic iris-like flower measurements (sepal and petal dimensions) "
        "for model prototyping, about 500 rows."
    )
    spec_text = st.text_area("Describe the dataset you want", value=default_spec)

    n_rows = st.number_input(
        "Desired number of rows", min_value=50, max_value=tier_cfg["max_rows"], step=50, value=200
    )
    req_features = st.slider(
        "Desired number of features (numeric only in this demo)", 2, 13, value=4
    )

    base_price = compute_price(tier, int(n_rows))
    monthly = base_price / float(emi_months)
    st.markdown(
        f"- **Base price**: `{base_price:.4f}` TOK  \n"
        f"- Upfront locked (this run): `{monthly:.4f}` TOK  \n"
        f"- Future installments (simulated): `{base_price - monthly:.4f}` TOK"
    )

    if st.button("Submit request, run RAG, and lock escrow"):
        top_name, scores, ranked = rag_rank_datasets(spec_text)
        X_ref, feat_names, desc = get_reference_dataset(top_name)
        used_features = min(req_features, X_ref.shape[1])
        X_ref = X_ref[:, :used_features]
        feat_names_used = feat_names[:used_features]

        spec_vec = build_spec_vector(scores, int(n_rows), used_features, tier_cfg["max_rows"])
        upfront_needed = monthly

        if st.session_state.buyer_balance < upfront_needed:
            st.error("Insufficient buyer balance to lock upfront payment in escrow.")
            logger.warning(
                f"Request rejected: insufficient buyer balance | needed={upfront_needed:.4f}, "
                f"balance={st.session_state.buyer_balance:.4f}"
            )
        else:
            st.session_state.buyer_balance -= upfront_needed
            st.session_state.escrow_balance += upfront_needed

            st.session_state.current_spec = {
                "spec_text": spec_text,
                "tier": tier,
                "rows": int(n_rows),
                "features": used_features,
                "feature_names": feat_names_used,
                "ref_name": top_name,
                "ref_scores": scores,
                "ref_ranked": ranked,
                "ref_data": X_ref,
                "spec_vec": spec_vec,
                "emi_months": emi_months,
                "upfront_locked": upfront_needed,
                "bounty": bounty,
                "status": "escrow_locked",
                "escrow_settled": False,
            }
            st.session_state.trained_model = None
            st.session_state.synthetic_data = None
            st.session_state.last_quality = None
            st.session_state.last_details = None
            st.session_state.generation_meta = None

            logger.info(
                f"Request accepted | ref={top_name}, rows={n_rows}, features={used_features}, "
                f"upfront_locked={upfront_needed:.4f}, tier={tier}"
            )

            st.success(
                f"Request accepted. Selected reference dataset: **{top_name}**. "
                f"Upfront `{upfront_needed:.4f}` TOK locked in escrow."
            )

    spec = st.session_state.current_spec
    if spec is not None:
        st.subheader("RAG Reference Ranking")
        df_rank = pd.DataFrame(
            [{"dataset": n, "relevance": s} for n, s in spec["ref_ranked"]]
        )
        st.table(df_rank)

        st.markdown(
            f"**Chosen reference dataset**: `{spec['ref_name']}` "
            f"({spec['features']} features used)."
        )

    # ---- Step 2: Train adaptive Transformer GAN (RAGen) ----
    st.header("2. Adaptive Transformer GAN Training (RAGen)")

    if spec is None:
        st.info("Submit a request first to train a Transformer-based GAN conditioned on a reference dataset.")
    else:
        cols = st.columns(3)
        with cols[0]:
            base_epochs = 200
            effective_epochs = int(base_epochs * st.session_state.feedback_factor)
            st.write(f"Planned epochs: **{effective_epochs}**")
        with cols[1]:
            st.write("Generator: **Mixture-of-Experts Transformer** with 2 experts.")
        with cols[2]:
            st.write("Condition vector: per-feature means & stds from retrieved reference data.")

        if st.button("Train / Refresh RAGen on retrieved reference data"):
            X_ref = spec["ref_data"]
            spec_vec = spec["spec_vec"]

            with st.spinner("Training Transformer-based RAGen on reference data..."):
                model_dict = train_ragen(
                    X_ref,
                    spec_vec,
                    device=device,
                    epochs=effective_epochs,
                    batch_size=64,
                    noise_dim=16,
                )
            st.session_state.trained_model = model_dict

            arch = model_dict["arch"]
            st.success(
                f"RAGen trained for {effective_epochs} epochs. "
                f"Expert-1 weight w1 ≈ {model_dict['w1']:.2f} | "
                f"d_model={arch['d_model']}, heads={arch['n_heads']}, layers={arch['num_layers']}."
            )

    # ---- Step 3: Generate synthetic + automatic quality verification ----
    st.header("3. Generate Synthetic Data & ML-Based Quality Gate")

    model_dict = st.session_state.trained_model
    if spec is None or model_dict is None:
        st.info("Train the Transformer GAN after submitting a request to generate synthetic data.")
    else:
        seed = st.number_input("Random seed for generation", min_value=0, max_value=9999, value=42)
        auto_threshold = 0.7

        if st.button("Generate synthetic data and run verifier"):
            with st.spinner("Generating synthetic data with Transformer MoE..."):
                syn = generate_synthetic(
                    model_dict, n_rows=spec["rows"], device=device, seed=int(seed)
                )
            st.session_state.synthetic_data = syn

            # Save generation metadata for explanation
            arch = model_dict["arch"]
            st.session_state.generation_meta = {
                "ref_name": spec["ref_name"],
                "rows": spec["rows"],
                "features": spec["features"],
                "noise_dim": model_dict["noise_dim"],
                "d_model": arch["d_model"],
                "n_heads": arch["n_heads"],
                "num_layers": arch["num_layers"],
                "ff_dim": arch["ff_dim"],
                "w1": model_dict["w1"],
                "seed": int(seed),
                "cond_dim": len(model_dict["cond_stats"]),
                "tier": spec["tier"],
            }

            with st.spinner("Running off-chain ML quality verifier..."):
                quality, details = verify_quality(spec["ref_data"], syn)
            st.session_state.last_quality = quality
            st.session_state.last_details = details

            # Escrow settlement based on quality
            handle_escrow_settlement(quality, auto_threshold, spec["bounty"])

            st.subheader("Verifier Result")
            colq1, colq2 = st.columns(2)
            with colq1:
                st.metric("Overall quality score", f"{quality:.3f}")
                st.write(
                    f"- AUC(real vs synthetic): `{details['auc_real_vs_synth']:.3f}`  \n"
                    f"- Mean feature hist. distance: `{details['mean_hist_distance']:.4f}`"
                )
            with colq2:
                if quality >= auto_threshold:
                    st.success(
                        f"Quality ≥ {auto_threshold:.2f}. Escrow released to provider. "
                        f"Status: **{spec['status']}**, bounty paid: "
                        f"`{spec.get('bounty_paid', 0.0):.2f}` TOK."
                    )
                else:
                    st.warning(
                        f"Quality < {auto_threshold:.2f}. Escrow refunded to buyer. "
                        f"Status: **{spec['status']}**."
                    )

            st.markdown("**Per-feature distribution distances (lower is better):**")
            feat_dist_df = pd.DataFrame(
                {
                    "feature": spec["feature_names"],
                    "hist_distance": details["feature_hist_distances"][: len(spec["feature_names"])],
                }
            )
            st.table(feat_dist_df)

    # ---- Step 4: Fingerprinting & Dataset Access Control ----
    st.header("4. Adaptive Fingerprinting & Dataset Access Control")

    spec = st.session_state.current_spec
    syn = st.session_state.synthetic_data
    model_dict = st.session_state.trained_model
    quality = st.session_state.last_quality

    if spec is None or syn is None or model_dict is None or quality is None:
        st.info("Complete the generation and verification steps to see fingerprint & download.")
    else:
        if spec["status"] != "released":
            st.warning(
                "Payment was not released to the provider (quality gate not passed). "
                "Synthetic dataset download is blocked."
            )
        else:
            latent, digest = compute_fingerprint(
                syn, model_dict["cond_stats"], model_dict["w1"]
            )

            st.subheader("Dataset Fingerprint")
            st.json(
                {
                    "latent_embedding_center": [float(f"{x:.4f}") for x in latent.tolist()],
                    "distributional_hash_sha256": digest,
                    "expert_weight_w1": float(f"{model_dict['w1']:.3f}"),
                }
            )

            df_syn = pd.DataFrame(syn, columns=spec["feature_names"])
            st.subheader("Preview of synthetic dataset")
            st.dataframe(df_syn.head())

            csv_bytes = df_syn.to_csv(index=False).encode("utf-8")
            st.download_button(
                "Download synthetic dataset (CSV)",
                data=csv_bytes,
                file_name=f"synthetic_{spec['ref_name']}_{spec['rows']}_rows.csv",
                mime="text/csv",
            )

    # ---- Step 4b: Explain how the dataset was generated ----
    st.header("How this dataset was generated (Transformer MoE pipeline)")

    gen_meta = st.session_state.generation_meta
    if gen_meta is None:
        st.info("Generate at least one dataset to see the generation pipeline explanation.")
    else:
        with st.expander("Show generation pipeline details", expanded=True):
            w1 = gen_meta["w1"]
            w2 = 1.0 - w1
            st.markdown(
                f"""
1. **Reference selection (RAG):**  
   - Your text spec was matched against small reference datasets using Jaccard similarity.  
   - The most relevant dataset was **`{gen_meta['ref_name']}`**.
2. **Conditioning statistics:**  
   - We computed per-feature mean & std from the reference data.  
   - These stats form a condition vector of dimension `{gen_meta['cond_dim']}` that guides generation.
3. **Mixture-of-Experts Transformer generator:**  
   - Architecture: **2 Transformer experts**, combined by a gating network.  
   - Each expert:  
     - d_model = `{gen_meta['d_model']}`  
     - attention heads = `{gen_meta['n_heads']}`  
     - encoder layers = `{gen_meta['num_layers']}`  
     - feed-forward dim = `{gen_meta['ff_dim']}`  
   - Gating weights:  
     - Expert-1 contribution `w1 = {w1:.2f}`  
     - Expert-2 contribution `w2 = {w2:.2f}`
4. **Row-wise sampling:**  
   - For each of the `{gen_meta['rows']}` rows, a latent vector **z** in ℝ^{gen_meta['noise_dim']} is sampled (seed = `{gen_meta['seed']}`).  
   - The same z and condition vector are broadcast across `{gen_meta['features']}` feature tokens.  
   - Each expert's Transformer encoder models interactions between feature tokens.  
   - A linear head maps each token to a numeric feature value.  
   - Final synthetic row = `w1 * expert1_output + w2 * expert2_output`, followed by inverse scaling back to the original feature space.
5. **Verification & payment:**  
   - An off-chain ML verifier trains a classifier to distinguish real vs synthetic and checks per-feature histograms.  
   - If the consolidated quality score passes the threshold, escrow is released and (optionally) a bounty is paid.
                """
            )

    # ---- Step 5: Feedback-driven optimization ----
    st.header("5. Feedback-Driven Generator Optimization")

    if st.session_state.synthetic_data is None:
        st.info("Generate at least one dataset to provide feedback.")
    else:
        colf1, colf2 = st.columns(2)
        with colf1:
            rating = st.slider("Rate the last dataset (1–5)", 1, 5, 4)
        with colf2:
            if st.button("Submit feedback"):
                update_feedback(rating)
                st.success(
                    f"Feedback recorded. Running-average rating: "
                    f"{np.mean(st.session_state.ratings):.2f}. "
                    f"Future training epochs will be scaled by "
                    f"{st.session_state.feedback_factor:.2f}."
                )

    # ---- Logs viewer ----
    st.header("Protocol Logs")

    if st.session_state.log_records:
        st.text("\n".join(st.session_state.log_records[-100:]))
    else:
        st.info("No logs yet.")

    try:
        with open("ragen.log", "r", encoding="utf-8") as f:
            log_content = f.read()
        st.download_button(
            "Download full log file (ragen.log)",
            data=log_content,
            file_name="ragen.log",
            mime="text/plain",
        )
    except FileNotFoundError:
        pass


if __name__ == "__main__":
    main()