"""Kisan Mitra — Streamlit single-column mobile-first crop advisory app."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

import streamlit as st

from src import kb, weather
from src.config import (
    ALL_LANGUAGES,
    PRIMARY_MODEL,
    PROMPT_VERSION,
    UI_DISPLAY_NAME,
    get_enabled_languages,
)
from src.i18n import t
from src.pipeline import run_pipeline

st.set_page_config(
    page_title=UI_DISPLAY_NAME,
    page_icon="🌱",
    layout="centered",
    initial_sidebar_state="collapsed",
)

# High-contrast, large touch targets, clean Indic-friendly fonts (no pill clutter)
st.markdown(
    """
    <style>
      .stApp { background-color: #f7f8f5; color: #162218; }
      .block-container { max-width: 640px; padding-top: 3.5rem; padding-bottom: 3rem; }
      div.stButton > button {
        width: 100%;
        min-height: 52px;
        font-size: 1.1rem;
        font-weight: 700;
        border-radius: 10px;
        background-color: #1b5e20;
        color: #ffffff;
        border: none;
      }
      div.stButton > button:hover { background-color: #144718; color: #ffffff; }
      .km-card {
        background: #ffffff;
        border: 1px solid #d9e0d7;
        border-radius: 10px;
        padding: 1rem 1.1rem;
        margin-bottom: 0.75rem;
      }
      .km-label {
        font-size: 0.85rem;
        font-weight: 700;
        color: #445446;
        margin-bottom: 0.35rem;
      }
      .km-value { font-size: 1.05rem; line-height: 1.5; color: #162218; }
      .km-conf-high { color: #1b5e20; font-weight: 700; }
      .km-conf-medium { color: #9a5b00; font-weight: 700; }
      .km-conf-low { color: #b71c1c; font-weight: 700; }
      .km-warn {
        background: #fff8e6;
        border: 1px solid #e6c677;
        border-radius: 10px;
        padding: 1rem 1.1rem;
        margin-bottom: 0.75rem;
        color: #4a3400;
      }
      .km-disclaimer {
        background: #eef2ec;
        border: 1px solid #cfd8cc;
        border-radius: 8px;
        padding: 0.85rem 1rem;
        font-size: 0.9rem;
        color: #2f3d30;
        margin-top: 1rem;
      }
    </style>
    """,
    unsafe_allow_html=True,
)


def _render_card(title: str, body_html: str, warn: bool = False) -> None:
    cls = "km-warn" if warn else "km-card"
    st.markdown(
        f'<div class="{cls}"><div class="km-label">{title}</div><div class="km-value">{body_html}</div></div>',
        unsafe_allow_html=True,
    )


def main() -> None:
    enabled_codes = get_enabled_languages()
    if "selected_lang" not in st.session_state or st.session_state["selected_lang"] not in enabled_codes:
        st.session_state["selected_lang"] = enabled_codes[0]

    lang = st.session_state["selected_lang"]

    # Sidebar: Demo mode, prompt version, model in use
    with st.sidebar:
        st.subheader(t(lang, "sidebar_heading"))
        demo_mode = st.toggle(t(lang, "sidebar_demo"), value=False, key="demo_mode_toggle")
        st.text(f"{t(lang, 'sidebar_prompt')}: {PROMPT_VERSION}")
        active_model = st.session_state.get("active_model", PRIMARY_MODEL)
        st.text(f"{t(lang, 'sidebar_model')}: {active_model}")

    # Title
    st.title(t(lang, "app_title"))
    st.caption(t(lang, "app_subtitle"))

    # 1. Language selector (order: language, photo, question, district, Get advice)
    lang_choice = st.selectbox(
        t(lang, "language_label"),
        options=enabled_codes,
        index=enabled_codes.index(lang),
        format_func=lambda code: f"{ALL_LANGUAGES[code]['native_name']} ({ALL_LANGUAGES[code]['name']})",
    )
    if lang_choice != lang:
        st.session_state["selected_lang"] = lang_choice
        st.rerun()

    # 2. Photo upload
    uploaded = st.file_uploader(
        t(lang, "photo_label"),
        type=["jpg", "jpeg", "png"],
        help=t(lang, "photo_help"),
    )
    if uploaded is not None:
        st.image(uploaded, width="stretch")

    # 3. Question
    question = st.text_input(
        t(lang, "question_label"),
        placeholder=t(lang, "question_placeholder"),
    )

    # 4. District
    districts = weather.load_districts()
    district_names = [d["name"] for d in districts]
    district = st.selectbox(t(lang, "district_label"), options=district_names, index=0)

    # 5. Large "Get advice" button
    submitted = st.button(t(lang, "submit_button"), type="primary", width="stretch")

    if submitted:
        if uploaded is None:
            st.warning(t(lang, "error_no_photo"))
        else:
            img_bytes = uploaded.getvalue()
            with st.spinner(t(lang, "loading_text")):
                try:
                    result: Dict[str, Any] = run_pipeline(
                        image_bytes=img_bytes,
                        language=lang,
                        district=district,
                        question=question,
                        demo_mode=demo_mode,
                    )
                    st.session_state["last_result"] = result
                    st.session_state["active_model"] = result.get("model_used", PRIMARY_MODEL)
                    # Clean ephemeral temp audio file after reading bytes into memory
                    audio_path = result.get("audio_path")
                    if audio_path and Path(audio_path).exists() and not result.get("audio_bytes"):
                        result["audio_bytes"] = Path(audio_path).read_bytes()
                    if audio_path and Path(audio_path).exists():
                        try:
                            Path(audio_path).unlink()
                        except OSError:
                            pass
                except Exception as exc:
                    st.error(f"{t(lang, 'error_pipeline')} ({exc})")

    result = st.session_state.get("last_result")
    if result:
        r = result["reason_json"]
        flags = result.get("flags", {})
        eff_lang = result.get("effective_language", lang)

        # Diagnosis card
        diag_text = f"<strong>{r.get('crop', '')}</strong> — {r.get('likely_issue', '')}"
        _render_card(t(eff_lang, "card_diagnosis"), diag_text)

        # Audio player directly below diagnosis
        if result.get("audio_bytes"):
            st.markdown(f"**{t(eff_lang, 'audio_heading')}**")
            st.audio(result["audio_bytes"], format="audio/mp3")
        elif result.get("tts_failed"):
            st.info(t(eff_lang, "tts_unavailable"))
        if result.get("spoken_text"):
            st.caption(result["spoken_text"])

        # Confidence card (colour + word)
        conf = r.get("confidence", "low")
        conf_label = t(eff_lang, f"conf_{conf}")
        conf_cls = f"km-conf-{conf}" if conf in {"high", "medium", "low"} else "km-conf-low"
        _render_card(t(eff_lang, "card_confidence"), f'<span class="{conf_cls}">{conf_label} ({conf})</span>')

        # Evidence card
        _render_card(t(eff_lang, "card_evidence"), r.get("evidence_in_photo", "—"))

        # Do today card (includes low-cost steps if present and not low confidence)
        steps = r.get("low_cost_treatment") or []
        do_today_html = r.get("do_today", "")
        if steps:
            items_html = "".join(f"<li>{s}</li>" for s in steps)
            do_today_html = f"{do_today_html}<ul style='margin:0.4rem 0 0 1.2rem'>{items_html}</ul>"
        _render_card(t(eff_lang, "card_do_today"), do_today_html, warn=bool(flags.get("low_confidence")))

        # Avoid card
        _render_card(t(eff_lang, "card_avoid"), r.get("avoid", "—"))

        # Weather card
        weather_warn = bool(flags.get("rain_override") or flags.get("wind_flag") or flags.get("weather_unavailable"))
        _render_card(t(eff_lang, "card_weather"), r.get("weather_note", "—"), warn=weather_warn)

        # Ask an expert card
        _render_card(t(eff_lang, "card_expert"), r.get("when_to_consult_expert", t(eff_lang, "expert_default")))

        # Subtle runtime notes
        notes = []
        if flags.get("used_cache"):
            notes.append(t(eff_lang, "flag_cache"))
        if flags.get("used_fallback_model"):
            notes.append(t(eff_lang, "flag_fallback"))
        if flags.get("language_regenerated"):
            notes.append(t(eff_lang, "flag_lang_fallback"))
        if notes:
            st.caption(" · ".join(notes))

        # Disclaimer on every result
        st.markdown(f'<div class="km-disclaimer">{t(eff_lang, "disclaimer")}</div>', unsafe_allow_html=True)

        # Knowledge-pack verification list
        all_kb = kb.load_knowledge_pack()
        used_ids = set(r.get("kb_refs") or [])
        with st.expander(t(eff_lang, "kb_notice_title")):
            st.write(t(eff_lang, "kb_notice_body"))
            for entry in all_kb:
                marker = " [cited]" if entry["id"] in used_ids else ""
                st.write(f"- `{entry['id']}`{marker}: {entry['issue']} — *{entry['status']}* ({entry['source_note']})")


if __name__ == "__main__":
    main()
