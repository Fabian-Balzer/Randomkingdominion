"""The section to copy or download an image of the result."""

import base64
from string import Template

import streamlit as st

from .run_state import QuizRunState
from .share_image import MAX_PLAYER_NAME_LENGTH, get_quiz_share_png
from .util import QUIZ_PLAYER_NAME_KEY, load_quiz_widget_value, save_quiz_widget_value

# Streamlit has no element to copy an image. The ClipboardItem gets a promise
# instead of the blob, so that the write still counts as part of the click (Safari).
_COPY_IMAGE_HTML = Template(
    """<button id="quiz-share-copy" style="font: inherit; color: inherit; cursor: pointer;
    background: transparent; border: 1px solid rgba(128, 128, 128, 0.4);
    border-radius: 0.5rem; padding: 0.4rem 0.8rem;">📋 Copy image</button>
<script>
(() => {
  const button = document.getElementById("quiz-share-copy");
  const label = button.textContent;
  const showResult = (text) => {
    button.textContent = text;
    setTimeout(() => { button.textContent = label; }, 3000);
  };
  button.addEventListener("click", () => {
    try {
      const blob = fetch("data:image/png;base64,$png").then((r) => r.blob());
      navigator.clipboard
        .write([new ClipboardItem({ "image/png": blob })])
        .then(() => showResult("✅ Copied!"))
        .catch(() => showResult("❌ Not supported here, please download"));
    } catch {
      showResult("❌ Not supported here, please download");
    }
  });
})();
</script>"""
)


def _build_copy_image_button(png: bytes) -> None:
    html = _COPY_IMAGE_HTML.substitute(png=base64.b64encode(png).decode("ascii"))
    st.html(html, width="content", unsafe_allow_javascript=True)


@st.fragment
def build_share_section(run_state: QuizRunState) -> None:
    """An image of the result to copy or download, e.g. to share it on Discord.
    Only drawn while the expander is open, as that takes a few seconds for a run."""
    expander = st.expander(
        "Share your result as an image",
        icon="📤",
        key="quiz_share_expander",
        # Tracks whether it's open
        on_change="rerun",
    )
    with expander:
        if not expander.open:
            return
        player_name = st.text_input(
            "Your name on the image (optional)",
            max_chars=MAX_PLAYER_NAME_LENGTH,
            key=load_quiz_widget_value(st.session_state, QUIZ_PLAYER_NAME_KEY),
            on_change=save_quiz_widget_value,
            args=(st.session_state, QUIZ_PLAYER_NAME_KEY),
        )
        with st.spinner("Drawing your result..."):
            png = get_quiz_share_png(run_state, player_name or "")
        date = run_state.completed_rounds[-1].end_time.strftime("%Y-%m-%d")
        with st.container(horizontal=True):
            _build_copy_image_button(png)
            st.download_button(
                "Download",
                png,
                file_name=f"dominion_quiz_{date}.png",
                mime="image/png",
                icon="💾",
                on_click="ignore",
            )
        st.image(png, width="stretch")
