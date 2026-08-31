from imgcompress.coordinate_parser import OCRLine, parse_coordinates


def test_parses_labeled_coordinate_variants_and_adjacent_lines():
    cases = [
        ([OCRLine("Lat: -6.200000 Long: 106.816700", 0.95, 0)], -6.2, 106.8167),
        ([OCRLine("Latitude = -6,200000", 0.90, 0), OCRLine("Longitude: 106.816700°", 0.92, 1)], -6.2, 106.8167),
        ([OCRLine("Lat", 0.90, 0), OCRLine("-6.200000", 0.90, 1), OCRLine("Lng", 0.88, 2), OCRLine("106,816700", 0.88, 3)], -6.2, 106.8167),
    ]
    for lines, latitude, longitude in cases:
        result = parse_coordinates(lines)
        assert result is not None
        assert result.latitude == latitude
        assert result.longitude == longitude


def test_rejects_unlabeled_partial_and_out_of_range_coordinates():
    assert parse_coordinates([OCRLine("-7.5, 112.4", 0.99, 0)]) is None
    assert parse_coordinates([OCRLine("Lat: -7.5", 0.99, 0)]) is None
    assert parse_coordinates([OCRLine("Lat: 91 Long: 112", 0.99, 0)]) is None
    assert parse_coordinates([OCRLine("Lat: -7.5 Long: 181", 0.99, 0)]) is None


def test_requires_combined_confidence_and_selects_highest_complete_pair():
    lines = [
        OCRLine("Lat: -7.1 Long: 112.1", 0.69, 0),
        OCRLine("Lat: -6.200000 Long: 106.816700", 0.93, 1),
        OCRLine("Jl. 10 KM, 2026", 0.99, 2),
    ]
    result = parse_coordinates(lines)
    assert result is not None
    assert (result.latitude, result.longitude) == (-6.2, 106.8167)
    assert result.confidence >= 0.70


def test_accepts_cardinal_suffix_but_rejects_ambiguous_sign():
    result = parse_coordinates([OCRLine("Latitude 7.5 S Longitude 112.4 E", 0.95, 0)])
    assert result is not None
    assert (result.latitude, result.longitude) == (-7.5, 112.4)
    assert parse_coordinates([OCRLine("Latitude -7.5 S Longitude 112.4 E", 0.95, 0)]) is None
