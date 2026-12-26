from trips.domain.corridor import grid_points, grid_shape, pad_bbox, validate_bbox


def test_pad_bbox_expands_about_twenty_five_miles():
    west, south, east, north = pad_bbox((-104.99, 39.74, -87.63, 41.88))
    assert west < -104.99
    assert east > -87.63
    assert south < 39.74
    assert north > 41.88
    assert abs((41.88 + 0.37) - north) < 0.05


def test_grid_points_cover_bbox_corners():
    points = grid_points((-105.0, 39.0, -87.0, 42.0), size=10)
    assert len(points) == 100
    lats = {round(lat, 4) for lat, _lon in points}
    lons = {round(lon, 4) for _lat, lon in points}
    assert min(lats) == 39.0
    assert max(lats) == 42.0
    assert min(lons) == -105.0
    assert max(lons) == -87.0


def test_grid_shape_uses_more_columns_on_a_wide_corridor():
    rows, cols = grid_shape((-105.5, 38.4, -87.1, 42.3))
    assert cols > rows
    assert 6 <= rows <= 12
    assert 6 <= cols <= 18
    points = grid_points((-105.5, 38.4, -87.1, 42.3), rows=rows, cols=cols)
    assert len(points) == rows * cols


def test_validate_bbox_rejects_inverted_and_oversized():
    try:
        validate_bbox((-87.0, 42.0, -105.0, 39.0))
        raise AssertionError("inverted bbox should fail")
    except ValueError:
        pass
    try:
        validate_bbox((-120.0, 30.0, -50.0, 45.0))
        raise AssertionError("oversized bbox should fail")
    except ValueError:
        pass
