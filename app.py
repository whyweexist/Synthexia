# streamlit_app.py
# Trustless Synthetic Data Marketplace (RAGen demo)
#
# Single-file Streamlit prototype implementing:
# - Spec2Data request engine
# - Light RAG over small reference datasets
# - Mixture-of-experts GAN (RAGen) conditioned on retrieved stats
# - Off-chain ML quality verifier before escrow release
# - Adaptive fingerprinting
# - Tiered pricing, EMI-style payment, dataset bounties
#
# Run with:
#   streamlit run streamlit_app.py

import re
import hashlib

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
    tokens = set(re.findall(r"\w+", spec_text.lower()))
    scores = {}
    for name, meta in REF_META.items():
        desc_tokens = set(meta["description"].split())
        if tokens:
            score = len(tokens & desc_tokens) / len(tokens | desc_tokens)
        else:
            score = 0.0
        scores[name] = score

    # If all zero, fall back to uniform scores
    if max(scores.values()) == 0.0:
        scores = {k: 1.0 / len(scores) for k in scores}

    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    top_name = ranked[0][0]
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
# GAN: RAGen (mixture-of-experts)
# ----------------------------

class GeneratorExpert(nn.Module):
    def __init__(self, noise_dim: int, cond_dim: int, out_dim: int, hidden_dim: int = 64):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(noise_dim + cond_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, out_dim),
        )

    def forward(self, z, cond):
        # z: [B, noise_dim], cond: [B, cond_dim]
        x = torch.cat([z, cond], dim=1)
        return self.net(x)


class RAGenerator(nn.Module):
    """Two-generator mixture-of-experts, conditioned on reference stats."""

    def __init__(self, noise_dim: int, cond_dim: int, out_dim: int, hidden_dim: int = 64):
        super().__init__()
        self.g1 = GeneratorExpert(noise_dim, cond_dim, out_dim, hidden_dim)
        self.g2 = GeneratorExpert(noise_dim, cond_dim, out_dim, hidden_dim)

    def forward(self, z, cond, w1: float = 0.5):
        out1 = self.g1(z, cond)
        out2 = self.g2(z, cond)
        return w1 * out1 + (1.0 - w1) * out2


class Discriminator(nn.Module):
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
):
    """Train mixture-of-experts GAN (RAGen) on reference data."""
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

    gen = RAGenerator(noise_dim, cond_dim, d_dim).to(device)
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

    return {
        "generator": gen,
        "discriminator": disc,
        "scaler": scaler,
        "cond_stats": cond_stats,
        "w1": w1,
        "noise_dim": noise_dim,
    }


def generate_synthetic(model_dict, n_rows: int, device: torch.device, seed: int = 42):
    gen = model_dict["generator"].to(device)
    scaler = model_dict["scaler"]
    cond_stats = model_dict["cond_stats"]
    w1 = model_dict["w1"]
    noise_dim = model_dict["noise_dim"]

    gen.eval()
    np.random.seed(seed)
    torch.manual_seed(seed)

    cond_tensor_single = torch.tensor(cond_stats, dtype=torch.float32, device=device)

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


def handle_escrow_settlement(quality: float, threshold: float, bounty: float):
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
    else:
        # Refund buyer
        st.session_state.escrow_balance -= upfront
        st.session_state.buyer_balance += upfront
        spec["status"] = "refunded"
        spec["bounty_paid"] = 0.0

    spec["escrow_settled"] = True


def update_feedback(rating: int):
    st.session_state.ratings.append(rating)
    avg = float(np.mean(st.session_state.ratings))
    # Adjust training epochs around base based on feedback (±20%)
    st.session_state.feedback_factor = 1.0 + (avg - 3.0) / 10.0


# ----------------------------
# Streamlit UI
# ----------------------------

def main():
    init_state()
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    st.set_page_config(page_title="RAGen Trustless Synthetic Data", layout="wide")
    st.title("Adaptive Synthetic Data Marketplace (RAGen Prototype)")
    st.caption(
        "Generates synthetic data via a small GAN (mixture-of-experts) conditioned on "
        "retrieved real reference data, with automatic ML-based quality verification "
        "before escrow payment release."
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

    # ---- Step 2: Train adaptive GAN (RAGen) ----
    st.header("2. Adaptive GAN Training (RAGen)")

    if spec is None:
        st.info("Submit a request first to train a GAN conditioned on a reference dataset.")
    else:
        cols = st.columns(3)
        with cols[0]:
            base_epochs = 200
            effective_epochs = int(base_epochs * st.session_state.feedback_factor)
            st.write(f"Planned epochs: **{effective_epochs}**")
        with cols[1]:
            st.write("Mixture-of-experts with 2 generator heads.")
        with cols[2]:
            st.write("Condition vector: means & stds from retrieved reference data.")

        if st.button("Train / Refresh RAGen on retrieved reference data"):
            X_ref = spec["ref_data"]
            spec_vec = spec["spec_vec"]

            with st.spinner("Training RAGen (small GAN) on reference data..."):
                model_dict = train_ragen(
                    X_ref,
                    spec_vec,
                    device=device,
                    epochs=effective_epochs,
                    batch_size=64,
                    noise_dim=16,
                )
            st.session_state.trained_model = model_dict
            st.success(
                f"RAGen trained for {effective_epochs} epochs. "
                f"Expert-1 weight w1 ≈ {model_dict['w1']:.2f}"
            )

    # ---- Step 3: Generate synthetic + automatic quality verification ----
    st.header("3. Generate Synthetic Data & ML-Based Quality Gate")

    model_dict = st.session_state.trained_model
    if spec is None or model_dict is None:
        st.info("Train the GAN after submitting a request to generate synthetic data.")
    else:
        seed = st.number_input("Random seed for generation", min_value=0, max_value=9999, value=42)
        auto_threshold = 0.7

        if st.button("Generate synthetic data and run verifier"):
            with st.spinner("Generating synthetic data..."):
                syn = generate_synthetic(
                    model_dict, n_rows=spec["rows"], device=device, seed=int(seed)
                )
            st.session_state.synthetic_data = syn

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

    # ---- Step 4: Fingerprinting & Download (only if payment released) ----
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


if __name__ == "__main__":
    main()