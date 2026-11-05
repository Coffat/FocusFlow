from collections.abc import Callable
from importlib import import_module
from unittest.mock import Mock

import pytest

from src.execution import public_api


@pytest.mark.parametrize(
    ("factory_attr", "register", "create", "module_name"),
    [
        (
            "_execution_sync_factory",
            public_api.register_execution_sync_factory,
            public_api.create_execution_schedule_sync_port,
            "src.execution.infrastructure.adapters",
        ),
        (
            "_execution_dashboard_factory",
            public_api.register_execution_dashboard_factory,
            public_api.create_execution_dashboard_query_port,
            "src.execution.infrastructure.adapters.execution_dashboard_adapter",
        ),
        (
            "_weekly_execution_metrics_factory",
            public_api.register_weekly_execution_metrics_factory,
            public_api.create_weekly_execution_metrics_port,
            "src.execution.infrastructure.adapters.weekly_execution_metrics_adapter",
        ),
        (
            "_execution_quality_telemetry_factory",
            public_api.register_execution_quality_telemetry_factory,
            public_api.create_execution_quality_telemetry_port,
            "src.execution.infrastructure.adapters.execution_quality_telemetry_adapter",
        ),
    ],
)
def test_execution_port_factory_registration_and_lazy_import(
    monkeypatch: pytest.MonkeyPatch,
    factory_attr: str,
    register: Callable[[object], None],
    create: Callable[[object], object],
    module_name: str,
) -> None:
    module = import_module(module_name)
    factory = Mock()
    session = object()
    monkeypatch.setattr(public_api, factory_attr, None)

    def register_on_import(name: str) -> object:
        assert name == module_name
        register(factory)
        return module

    importer = Mock(side_effect=register_on_import)
    monkeypatch.setattr("importlib.import_module", importer)

    assert create(session) is factory.return_value
    importer.assert_called_once_with(module_name)

    another_session = object()
    assert create(another_session) is factory.return_value
    importer.assert_called_once()
    assert factory.call_args_list[0].args == (session,)
    assert factory.call_args_list[1].args == (another_session,)
