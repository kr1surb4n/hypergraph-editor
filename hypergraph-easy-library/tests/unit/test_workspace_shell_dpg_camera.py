from workspace_shell_dpg.camera import Camera


# Check that converting world coordinates to screen and back returns the same point.
def test_world_screen_round_trip_at_zoom():
    cam = Camera(pan_x=10, pan_y=-5, zoom=2.0)
    sx, sy = cam.world_to_screen(20, 30)
    wx, wy = cam.screen_to_world(sx, sy)
    assert (round(wx, 6), round(wy, 6)) == (20, 30)
