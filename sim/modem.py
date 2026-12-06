SATELLITE_RESULT_SUCCESS = 0  # the session can continue in this mock step
SATELLITE_RESULT_NETWORK_TIMEOUT = 17  # the phone looked and gave up
SATELLITE_RESULT_NOT_REACHABLE = 18  # had a satellite, then lost the sky

POINTING_BUDGET_S = 60.0  # one minute is a guess for how long the phone looks


# Pretend modem, meaning one yes or no from the recorded sky, and it never sends
class StubModem:

    # Demo only mode for the simulation
    def __init__(self, demo_mode=True, emergency_mode=False, pointing_budget_s=POINTING_BUDGET_S):
        if emergency_mode:
            raise RuntimeError("This mock refuses emergency mode. Use demo mode only.")
        if not demo_mode:
            raise RuntimeError("This mock only starts in demo mode.")
        self.demo_mode = True
        self.emergency_mode = False
        self.pointing_budget_s = float(pointing_budget_s)
        self.acquired = False
        self.wait_seconds = 0.0

    # Clears the search so the next session starts from scratch
    def begin(self):
        self.acquired = False
        self.wait_seconds = 0.0

    # Return 0 to keep the session going, even if we are still waiting for coverage
    # A 17 or 18 ends the session. The mock never sends a datagram
    def send_datagram(self, sky_up, gap_seconds, hold_seconds, step_seconds):
        if self.emergency_mode:
            raise RuntimeError("This mock refuses emergency mode. Use demo mode only.")
        if sky_up:  # a satellite is high enough, so the search is over
            self.acquired = True
            self.wait_seconds = 0.0
            return SATELLITE_RESULT_SUCCESS

        self.wait_seconds += float(step_seconds)
        if float(gap_seconds) <= float(hold_seconds):  # dark, but still inside the gap this pass is willing to wait through
            return SATELLITE_RESULT_SUCCESS
        if not self.acquired and self.wait_seconds <= self.pointing_budget_s:  # still looking, and the search minute isn't used up yet
            return SATELLITE_RESULT_SUCCESS
        if not self.acquired:  # looked for the whole minute and never found one
            return SATELLITE_RESULT_NETWORK_TIMEOUT
        return SATELLITE_RESULT_NOT_REACHABLE  # sky stayed dark longer than the hold allows


# Stops the run if the modem starts accepting emergency mode or the wrong code
def check_contract():
    try:
        StubModem(emergency_mode=True)
    except RuntimeError:
        pass
    else:
        raise AssertionError("emergency mode must be refused")

    try:
        StubModem(demo_mode=False)
    except RuntimeError:
        pass
    else:
        raise AssertionError("demo mode is required")

    modem = StubModem()  # once a satellite is found, the next dark step with no hold is a lost link
    modem.begin()
    assert modem.send_datagram(True, 0, 0, 10) == SATELLITE_RESULT_SUCCESS
    assert modem.send_datagram(False, 10, 0, 10) == SATELLITE_RESULT_NOT_REACHABLE

    held = StubModem()  # a 30 second hold still accepts a 30 second gap, and 40 counts as lost
    held.begin()
    assert held.send_datagram(True, 0, 30, 10) == SATELLITE_RESULT_SUCCESS
    assert held.send_datagram(False, 10, 30, 10) == SATELLITE_RESULT_SUCCESS
    assert held.send_datagram(False, 30, 30, 10) == SATELLITE_RESULT_SUCCESS
    assert held.send_datagram(False, 40, 30, 10) == SATELLITE_RESULT_NOT_REACHABLE

    pointing = StubModem()  # before anything is found, dark steps still count as searching until 60 seconds
    pointing.begin()
    for gap in (10, 20, 30, 40, 50, 60):
        assert pointing.send_datagram(False, gap, 0, 10) == SATELLITE_RESULT_SUCCESS
    assert pointing.send_datagram(False, 70, 0, 10) == SATELLITE_RESULT_NETWORK_TIMEOUT
