"""sign_ins in jarvis_package.yaml: which shared account a package uses."""

from jarvis_command_sdk import generate_spec, generate_spec_markdown, validate_sign_ins


def _manifest(sign_ins, secrets=None):
    m = {
        "name": "calendar",
        "secrets": secrets if secrets is not None else [
            {"key": "CALENDAR_TYPE", "scope": "user", "value_type": "string"},
            {"key": "CALENDAR_URL", "scope": "integration", "value_type": "string"},
        ],
    }
    if sign_ins is not None:
        m["sign_ins"] = sign_ins
    return m


def test_valid_sign_ins_ok():
    assert validate_sign_ins(_manifest([
        {"provider": "microsoft", "setting": {"key": "CALENDAR_TYPE", "value": "microsoft"}},
        {"provider": "google"},
    ])) == []


def test_absent_sign_ins_ok():
    assert validate_sign_ins(_manifest(None)) == []
    assert validate_sign_ins({}) == []


def test_unknown_provider_is_error():
    errors = validate_sign_ins(_manifest([{"provider": "spotify"}]))
    assert len(errors) == 1 and "spotify" in errors[0]


def test_missing_provider_is_error():
    assert validate_sign_ins(_manifest([{}]))


def test_undeclared_setting_key_is_error():
    errors = validate_sign_ins(_manifest([
        {"provider": "google", "setting": {"key": "NOPE", "value": "google"}},
    ]))
    assert len(errors) == 1 and "NOPE" in errors[0]


def test_integration_secret_is_not_a_user_setting():
    errors = validate_sign_ins(_manifest([
        {"provider": "google", "setting": {"key": "CALENDAR_URL", "value": "x"}},
    ]))
    assert len(errors) == 1 and "CALENDAR_URL" in errors[0]


def test_setting_needs_value():
    assert validate_sign_ins(_manifest([
        {"provider": "google", "setting": {"key": "CALENDAR_TYPE"}},
    ]))


def test_malformed_shapes_are_errors():
    assert validate_sign_ins(_manifest({"provider": "google"}))
    assert validate_sign_ins(_manifest(["google"]))
    assert validate_sign_ins(_manifest([{"provider": "google", "setting": "CALENDAR_TYPE"}]))


def test_unhashable_values_are_errors_not_exceptions():
    assert validate_sign_ins(_manifest([{"provider": ["google"]}]))
    assert validate_sign_ins(_manifest([{"provider": "google", "setting": {"key": ["x"], "value": "a"}}]))
    # a list-valued secret key is skipped, so a setting naming it is undeclared
    assert validate_sign_ins(_manifest(
        [{"provider": "google", "setting": {"key": "a", "value": "a"}}],
        secrets=[{"key": ["a"], "scope": "user"}],
    ))
    assert validate_sign_ins(_manifest([], secrets=[{"key": ["a"], "scope": "user"}])) == []


def test_spec_has_sign_ins():
    field = generate_spec()["manifest_schema"]["fields"]["sign_ins"]
    assert field["type"] == "list[object]"
    assert set(field["item_fields"]["provider"]["valid_values"]) == {"google", "microsoft"}
    assert set(field["item_fields"]["setting"]["fields"]) == {"key", "value"}
    assert "`sign_ins`" in generate_spec_markdown()
