from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py")


def test_app_runs_both_samples_without_errors():
    at = AppTest.from_file(APP, default_timeout=120).run()
    assert not at.exception
    assert [t.label for t in at.tabs][:3] == ["Overview", "Recon detail", "Blocked credit"]
    assert any("126/126" in m.value for m in at.markdown)
    at.sidebar.radio[0].set_value(at.sidebar.radio[0].options[0]).run()
    assert not at.exception
    assert any("165/165" in m.value for m in at.markdown)
