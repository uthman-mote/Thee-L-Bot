from src.session import SessionController


def test_pause_resume_stop() -> None:
    session = SessionController()
    session.reset_stop()
    session.pause()
    assert session.paused
    session.resume()
    assert not session.paused
    assert session.wait_if_paused()
    session.stop()
    assert session.should_stop()
