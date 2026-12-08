"""`deploy.py --environment` (what the LakeLogic CI/CD workflow calls) retargets the pipelines.

The bundle is rendered for dev and the `lakecover` lakehouse. Deploying to prod must point every
pipeline's `environment` and `lakehouse_name` parameter at prod's values, and leave anything
someone edited by hand alone.
"""
import importlib.util
import json
from pathlib import Path

import pytest

FABRIC = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def deploy():
    spec = importlib.util.spec_from_file_location("lakecover_deploy", FABRIC / "deploy.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _params(obj, name):
    found = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "parameters" and isinstance(v, dict) and isinstance(v.get(name), dict) and "value" in v[name]:
                found.append(v[name]["value"])
            found += _params(v, name)
    elif isinstance(obj, list):
        for v in obj:
            found += _params(v, name)
    return found


def _pipelines():
    return [json.loads(p.read_text(encoding="utf-8")) for p in FABRIC.glob("pipelines/**/pipeline-content.json")]


def test_the_bundle_is_rendered_for_what_deploy_py_says(deploy):
    envs = {v for d in _pipelines() for v in _params(d, "environment")}
    lakehouses = {v for d in _pipelines() for v in _params(d, "lakehouse_name")}
    assert envs == {deploy.RENDERED_ENVIRONMENT}
    assert lakehouses == {deploy.RENDERED_LAKEHOUSE}


def test_prod_retargets_every_pipeline(deploy):
    for d in _pipelines():
        out = deploy._retarget(d, "prod", "lakecover_prod")
        assert set(_params(out, "environment")) <= {"prod"}
        assert set(_params(out, "lakehouse_name")) <= {"lakecover_prod"}


def test_no_environment_changes_nothing(deploy):
    for d in _pipelines():
        assert deploy._retarget(d, "", "lakecover") == d


def test_a_hand_edited_value_is_left_alone(deploy):
    d = {"parameters": {"environment": {"value": "staging", "type": "string"}}}
    assert deploy._retarget(d, "prod", "x") == d
