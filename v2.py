# streamlit_app.py
#
# Universal Spec2Data Generator
# -----------------------------
# - User writes *any* natural-language dataset specification.
# - A Transformer (zero-shot classifier) infers the domain (health, finance, ecommerce, generic, images).
# - A domain-specific synthetic generator creates the dataset.
# - Tabular datasets can be downloaded as CSV.
# - Metrics & charts (histograms, correlation heatmap, target distribution) are shown.
#
# Run with:
#   streamlit run streamlit_app.py
#
# Requirements (install with pip):
#   pip install streamlit transformers torch pandas numpy scikit-learn altair

import re
import numpy as np
import pandas as pd
import streamlit as st
import altair as alt

from typing import Dict, Any, Tuple, List, Optional

from transformers import pipeline


# =========================================================
# Transformer-based domain classifier (latest tech)
# =========================================================

@st.cache_resource(show_spinner=True)
def get_domain_classifier():
    """
    Zero-shot classifier based on a Transformer (DistilBART MNLI).
    Used to infer which domain the user specification most likely belongs to.
    """
    clf = pipeline(
        "zero-shot-classification",
        model="valhalla/distilbart-mnli-12-3",  # light-ish BART-based NLI model
    )
    return clf


def classify_domain(spec_text: str) -> Tuple[str, Dict[str, float]]:
    """
    Use zero-shot classification to map the spec to one of several domains.
    Returns:
      - best domain label
      - dict(domain -> score)
    """
    clf = get_domain_classifier()

    candidate_labels = [
        "health_medical",
        "finance",
        "ecommerce",
        "marketing",
        "generic_tabular",
        "images",
    ]

    res = clf(spec_text, candidate_labels)
    labels = res["labels"]
    scores = res["scores"]
    top = labels[0]
    score_map = {l: float(s) for l, s in zip(labels, scores)}
    return top, score_map


# =========================================================
# Utility: infer optional parameters from spec text
# =========================================================

def infer_int_from_spec(text: str, keywords: List[str], default: int, min_val: int, max_val: int) -> int:
    """
    Look for patterns like '1000 rows' or '50 features' in the spec text.
    Returns clamped integer between min_val and max_val, or default if not found.
    """
    text_l = text.lower()
    pattern = r"(\d{1,6})\s*(" + "|".join([re.escape(k) for k in keywords]) + r")"
    m = re.search(pattern, text_l)
    if m:
        try:
            val = int(m.group(1))
            return max(min_val, min(max_val, val))
        except Exception:
            return default
    return default


# =========================================================
# Synthetic dataset generators (tabular)
# =========================================================

def generate_health_records(n: int, spec_text: str, seed: int = 42) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Synthetic health / medical records dataset (tabular).
    Entirely synthetic; no real patient data.
    """
    rng = np.random.default_rng(seed)

    # Demographics
    age = rng.integers(18, 90, size=n)               # years
    sex = rng.integers(0, 2, size=n)                 # 0=female, 1=male

    # Anthropometrics
    bmi = rng.normal(27, 5, size=n)
    bmi = np.clip(bmi, 15, 50)

    # Vitals
    systolic_bp = rng.normal(120 + 0.4 * (age - 50), 15, size=n)
    systolic_bp = np.clip(systolic_bp, 80, 220)

    diastolic_bp = rng.normal(75 + 0.2 * (age - 50), 10, size=n)
    diastolic_bp = np.clip(diastolic_bp, 50, 130)

    heart_rate = rng.normal(72, 10, size=n)
    heart_rate = np.clip(heart_rate, 40, 150)

    # Labs
    cholesterol = rng.normal(190 + 0.6 * (bmi - 25), 30, size=n)
    cholesterol = np.clip(cholesterol, 100, 350)

    fasting_glucose = rng.normal(90 + 0.7 * (bmi - 25), 20, size=n)
    fasting_glucose = np.clip(fasting_glucose, 60, 280)

    hba1c = 4.5 + 0.03 * (fasting_glucose - 90) + rng.normal(0, 0.4, size=n)
    hba1c = np.clip(hba1c, 4.0, 14.0)

    # Simple risk models (synthetic only)
    logits_dm = (
        -10.0
        + 0.04 * (age - 45)
        + 0.08 * (bmi - 27)
        + 0.03 * (fasting_glucose - 100)
        + 0.5 * (hba1c - 6.5)
    )
    p_dm = 1.0 / (1.0 + np.exp(-logits_dm))
    diabetes = rng.binomial(1, np.clip(p_dm, 0.0, 1.0))

    logits_hd = (
        -8.0
        + 0.05 * (age - 50)
        + 0.03 * (cholesterol - 200)
        + 0.02 * (systolic_bp - 120)
        + 0.5 * diabetes
    )
    p_hd = 1.0 / (1.0 + np.exp(-logits_hd))
    heart_disease = rng.binomial(1, np.clip(p_hd, 0.0, 1.0))

    smoke_prob = 0.2 + 0.002 * (age - 20)
    smoke_prob = np.clip(smoke_prob, 0.05, 0.6)
    smoker = rng.binomial(1, smoke_prob)

    df = pd.DataFrame({
        "age": age,
        "sex_male": sex,
        "bmi": bmi,
        "systolic_bp": systolic_bp,
        "diastolic_bp": diastolic_bp,
        "heart_rate": heart_rate,
        "cholesterol": cholesterol,
        "fasting_glucose": fasting_glucose,
        "hba1c": hba1c,
        "smoker": smoker,
        "diabetes": diabetes,
        "heart_disease": heart_disease,
    })

    meta = {
        "domain": "health_medical",
        "label_cols": ["diabetes", "heart_disease"],
        "description": "Synthetic medical records with vitals, labs, and disease outcomes.",
    }
    return df, meta


def generate_finance_records(n: int, spec_text: str, seed: int = 42) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Synthetic finance / credit dataset.
    """
    rng = np.random.default_rng(seed)

    age = rng.integers(18, 80, size=n)
    income = rng.lognormal(mean=10.5, sigma=0.5, size=n)  # ~exp distribution
    income = np.clip(income, 10000, 300000)

    credit_score = rng.normal(680, 50, size=n)
    credit_score = np.clip(credit_score, 300, 850)

    loan_amount = rng.normal(0.2 * income, 0.1 * income, size=n)
    loan_amount = np.clip(loan_amount, 1000, 1000000)

    interest_rate = rng.normal(8 - 0.005 * (credit_score - 680), 1.0, size=n)
    interest_rate = np.clip(interest_rate, 2.0, 25.0)

    months = rng.integers(12, 72, size=n)

    # Default probability model
    logits_default = (
        -8.0
        + 0.00002 * (loan_amount - 50000)
        + 0.03 * (interest_rate - 8)
        - 0.01 * (credit_score - 680)
    )
    p_default = 1.0 / (1.0 + np.exp(-logits_default))
    defaulted = rng.binomial(1, np.clip(p_default, 0.0, 1.0))

    df = pd.DataFrame({
        "age": age,
        "annual_income": income,
        "credit_score": credit_score,
        "loan_amount": loan_amount,
        "interest_rate": interest_rate,
        "term_months": months,
        "defaulted": defaulted,
    })

    meta = {
        "domain": "finance",
        "label_cols": ["defaulted"],
        "description": "Synthetic credit risk / loan dataset with default label.",
    }
    return df, meta


def generate_ecommerce_records(n: int, spec_text: str, seed: int = 42) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Synthetic e-commerce / marketing dataset.
    """
    rng = np.random.default_rng(seed)

    user_age = rng.integers(18, 75, size=n)
    sessions_30d = rng.poisson(lam=10, size=n)
    pages_per_session = rng.normal(5, 2, size=n)
    pages_per_session = np.clip(pages_per_session, 1, 30)

    time_on_site = rng.normal(8 + 0.1 * (pages_per_session - 5), 3, size=n)  # minutes
    time_on_site = np.clip(time_on_site, 0.5, 60)

    countries = np.array(["US", "IN", "BR", "DE", "UK", "Other"])
    country = rng.choice(countries, size=n, p=[0.2, 0.25, 0.15, 0.1, 0.1, 0.2])

    devices = np.array(["mobile", "desktop", "tablet"])
    device = rng.choice(devices, size=n, p=[0.6, 0.3, 0.1])

    ad_clicks = rng.poisson(lam=2, size=n)

    # Purchase probability model
    logits_purchase = (
        -2.0
        + 0.03 * (sessions_30d - 10)
        + 0.08 * (pages_per_session - 5)
        + 0.06 * (time_on_site - 8)
        + 0.05 * ad_clicks
    )
    p_purchase = 1.0 / (1.0 + np.exp(-logits_purchase))
    purchased = rng.binomial(1, np.clip(p_purchase, 0.0, 1.0))

    df = pd.DataFrame({
        "user_age": user_age,
        "sessions_30d": sessions_30d,
        "pages_per_session": pages_per_session,
        "time_on_site_min": time_on_site,
        "country": country,
        "device": device,
        "ad_clicks": ad_clicks,
        "purchased": purchased,
    })

    meta = {
        "domain": "ecommerce",
        "label_cols": ["purchased"],
        "description": "Synthetic user behavior data with purchase label.",
    }
    return df, meta


def generate_generic_tabular(n: int, spec_text: str, seed: int = 42) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Generic tabular dataset: numeric features with correlated structure + a binary target.
    """
    rng = np.random.default_rng(seed)
    num_features = infer_int_from_spec(
        spec_text,
        keywords=["features", "feature", "columns", "variables"],
        default=5,
        min_val=2,
        max_val=50,
    )

    # Create correlated Gaussian features
    # Random positive semi-definite covariance matrix
    A = rng.normal(size=(num_features, num_features))
    cov = np.dot(A, A.T)
    cov /= np.mean(np.diag(cov))

    mean = np.zeros(num_features)
    X = rng.multivariate_normal(mean, cov + 1e-3 * np.eye(num_features), size=n)
    col_names = [f"feature_{i+1}" for i in range(num_features)]
    df = pd.DataFrame(X, columns=col_names)

    # Nonlinear binary target
    w = rng.normal(size=num_features)
    logits = X.dot(w) + 0.1 * (X[:, 0] ** 2) - 0.1 * (X[:, 1] ** 2)
    p = 1.0 / (1.0 + np.exp(-logits))
    target = rng.binomial(1, np.clip(p, 0.0, 1.0))

    df["target"] = target

    meta = {
        "domain": "generic_tabular",
        "label_cols": ["target"],
        "description": "Generic synthetic tabular data with correlated numeric features.",
    }
    return df, meta


# =========================================================
# Synthetic images (toy "medical" or generic images)
# =========================================================

def generate_synthetic_medical_images(
    n: int = 200,
    size: int = 64,
    lesion_prob: float = 0.5,
    seed: int = 42,
) -> Tuple[np.ndarray, np.ndarray, Dict[str, Any]]:
    """
    Generate a toy synthetic 'medical' image dataset.
    - Grayscale images [0,1], shape (size, size).
    - Some images contain a bright circular lesion-like spot.
    Returns:
        images: (n, size, size)
        labels: (n,) 0=normal, 1=lesion
        meta:   description dict
    """
    rng = np.random.default_rng(seed)
    images = []
    labels = []

    for i in range(n):
        img = rng.normal(0.1, 0.03, size=(size, size)).astype(np.float32)

        if rng.random() < lesion_prob:
            r = rng.integers(size // 8, size // 5)
            cx = rng.integers(r, size - r)
            cy = rng.integers(r, size - r)
            y, x = np.ogrid[:size, :size]
            mask = (x - cx) ** 2 + (y - cy) ** 2 <= r ** 2

            lesion_intensity = rng.uniform(0.5, 0.9)
            img[mask] += lesion_intensity
            label = 1
        else:
            label = 0

        img = np.clip(img, 0.0, 1.0)
        images.append(img)
        labels.append(label)

    images = np.stack(images).astype(np.float32)
    labels = np.array(labels, dtype=np.int64)

    meta = {
        "domain": "images",
        "label_name": "lesion",
        "description": "Toy grayscale medical-like images with/without a bright lesion.",
    }
    return images, labels, meta


# =========================================================
# Dispatcher: choose generator by domain
# =========================================================

def generate_data_from_spec(
    domain: str,
    n_samples: int,
    spec_text: str,
    seed: int = 42,
) -> Tuple[str, Any, Dict[str, Any]]:
    """
    Dispatch to the appropriate generator based on inferred domain.
    Returns:
      kind: "tabular" or "images"
      data: DataFrame (for tabular) or (images, labels) for images
      meta: metadata dictionary
    """
    domain_norm = domain.lower()
    if domain_norm.startswith("health"):
        df, meta = generate_health_records(n_samples, spec_text, seed)
        return "tabular", df, meta
    elif domain_norm.startswith("finance"):
        df, meta = generate_finance_records(n_samples, spec_text, seed)
        return "tabular", df, meta
    elif domain_norm.startswith("ecommerce") or domain_norm.startswith("marketing"):
        df, meta = generate_ecommerce_records(n_samples, spec_text, seed)
        return "tabular", df, meta
    elif domain_norm.startswith("images"):
        images, labels, meta = generate_synthetic_medical_images(n_samples, size=64, seed=seed)
        return "images", (images, labels), meta
    else:
        df, meta = generate_generic_tabular(n_samples, spec_text, seed)
        return "tabular", df, meta


# =========================================================
# Metrics & charts for tabular data
# =========================================================

def show_tabular_metrics_and_charts(df: pd.DataFrame, meta: Dict[str, Any]):
    st.subheader("Dataset preview")
    st.dataframe(df.head())

    st.subheader("Summary statistics")
    st.write(df.describe(include="all"))

    num_cols = list(df.select_dtypes(include=[np.number]).columns)

    if num_cols:
        st.subheader("Histograms for numeric features (first 5)")
        for col in num_cols[:5]:
            st.markdown(f"**{col}**")
            chart = (
                alt.Chart(df)
                .mark_bar()
                .encode(
                    x=alt.X(col, bin=alt.Bin(maxbins=30)),
                    y="count()",
                )
                .properties(height=200)
            )
            st.altair_chart(chart, use_container_width=True)

        if len(num_cols) >= 2:
            st.subheader("Correlation heatmap (numeric features)")
            corr = df[num_cols].corr().reset_index().melt("index")
            corr.columns = ["feature_x", "feature_y", "correlation"]
            heatmap = (
                alt.Chart(corr)
                .mark_rect()
                .encode(
                    x="feature_x:O",
                    y="feature_y:O",
                    color=alt.Color("correlation:Q", scale=alt.Scale(scheme="redblue", domain=(-1, 1))),
                    tooltip=["feature_x", "feature_y", "correlation"],
                )
                .properties(height=300)
            )
            st.altair_chart(heatmap, use_container_width=True)

    # Target / label distributions (if any)
    label_cols = meta.get("label_cols", [])
    if label_cols:
        st.subheader("Label / target distributions")
        for col in label_cols:
            if col in df.columns:
                st.markdown(f"**{col}**")
                value_counts = df[col].value_counts().reset_index()
                value_counts.columns = [col, "count"]
                chart = (
                    alt.Chart(value_counts)
                    .mark_bar()
                    .encode(
                        x=alt.X(col, sort="-y"),
                        y="count:Q",
                        tooltip=[col, "count"],
                    )
                    .properties(height=200)
                )
                st.altair_chart(chart, use_container_width=True)


# =========================================================
# Metrics & charts for image data
# =========================================================

def show_image_metrics_and_charts(images: np.ndarray, labels: np.ndarray, meta: Dict[str, Any]):
    st.subheader("Image previews")
    n_show = min(24, images.shape[0])
    cols = st.columns(6)
    for i in range(n_show):
        col = cols[i % 6]
        with col:
            st.image(images[i], use_column_width=True, clamp=True, caption=f"Label: {labels[i]}")

    st.subheader("Label distribution")
    unique, counts = np.unique(labels, return_counts=True)
    df_lbl = pd.DataFrame({"label": unique, "count": counts})
    chart = (
        alt.Chart(df_lbl)
        .mark_bar()
        .encode(x="label:O", y="count:Q", tooltip=["label", "count"])
    )
    st.altair_chart(chart, use_container_width=True)

    st.subheader("Image intensity statistics")
    means = images.mean(axis=(1, 2))
    df_int = pd.DataFrame({"mean_intensity": means})
    chart_int = (
        alt.Chart(df_int)
        .mark_bar()
        .encode(x=alt.X("mean_intensity", bin=alt.Bin(maxbins=30)), y="count()")
    )
    st.altair_chart(chart_int, use_container_width=True)


# =========================================================
# Streamlit UI
# =========================================================

def main():
    st.set_page_config(page_title="Universal Spec2Data Generator", layout="wide")

    st.title("Universal Spec2Data Synthetic Data Generator")
    st.caption(
        "Describe any dataset you want in natural language. "
        "A Transformer-based engine infers the domain and generates synthetic data "
        "you can explore visually and download as CSV (for tabular)."
    )

    st.markdown("### 1. Describe the dataset you want")

    default_spec = (
        "I need a health / medical dataset of 2,000 patient records with "
        "age, BMI, blood pressure, cholesterol, glucose, and binary labels "
        "for diabetes and heart disease for a classification problem."
    )

    spec_text = st.text_area(
        "Dataset specification (natural language)",
        value=default_spec,
        height=150,
    )

    # Infer suggested sample size from text (if something like "2000 records" appears)
    suggested_n = infer_int_from_spec(
        spec_text,
        keywords=["rows", "records", "samples", "entries", "patients", "users"],
        default=1000,
        min_val=50,
        max_val=50000,
    )

    n_samples = st.number_input(
        "Number of data points to generate",
        min_value=50,
        max_value=50000,
        value=int(suggested_n),
        step=50,
    )

    seed = st.number_input("Random seed", min_value=0, max_value=10_000, value=42, step=1)

    if st.button("Generate synthetic dataset"):
        with st.spinner("Inferring domain with Transformer and generating data..."):
            # Domain inference
            top_domain, domain_scores = classify_domain(spec_text)

            # Show domain classification result
            st.subheader("Inferred domain (Transformer zero-shot classification)")
            st.write(f"**Most likely domain**: `{top_domain}`")

            df_domain = pd.DataFrame(
                {
                    "domain": list(domain_scores.keys()),
                    "score": list(domain_scores.values()),
                }
            )
            chart_domain = (
                alt.Chart(df_domain)
                .mark_bar()
                .encode(
                    x=alt.X("domain:O", sort="-y"),
                    y="score:Q",
                    tooltip=["domain", "score"],
                )
                .properties(height=200)
            )
            st.altair_chart(chart_domain, use_container_width=True)

            # Generate data from inferred domain
            kind, data, meta = generate_data_from_spec(
                domain=top_domain,
                n_samples=int(n_samples),
                spec_text=spec_text,
                seed=int(seed),
            )

        st.markdown("---")
        st.subheader("2. Generated dataset overview")
        st.write(f"**Domain**: `{meta.get('domain')}`  \n**Description**: {meta.get('description')}")

        if kind == "tabular":
            df = data

            # Show metrics & charts
            show_tabular_metrics_and_charts(df, meta)

            # CSV download
            st.subheader("Download")
            csv_bytes = df.to_csv(index=False).encode("utf-8")
            st.download_button(
                "Download synthetic dataset as CSV",
                data=csv_bytes,
                file_name=f"synthetic_{meta.get('domain', 'data')}_{n_samples}_rows.csv",
                mime="text/csv",
            )

        elif kind == "images":
            images, labels = data
            show_image_metrics_and_charts(images, labels, meta)
            st.info(
                "Image data is not exported as CSV here. "
                "You can adapt the code to save PNGs or NumPy arrays as needed."
            )


if __name__ == "__main__":
    main()