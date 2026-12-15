# SPDX-FileCopyrightText: 2016-2019 CERN.
# SPDX-FileCopyrightText: 2025-2026 Graz University of Technology.
# SPDX-FileCopyrightText: 2026 CESNET z.s.p.o.
# SPDX-License-Identifier: MIT


"""Pytest configuration."""

import os
import sys
import uuid
from copy import deepcopy
from io import BytesIO
from types import ModuleType

import pytest
from invenio_app.factory import create_api
from invenio_db import db as db_
from invenio_files_rest.models import Bucket
from invenio_pidstore import current_pidstore
from invenio_records_rest.config import RECORDS_REST_ENDPOINTS
from invenio_records_rest.utils import allow_all

from invenio_records_files.api import Record
from invenio_records_files.api import Record as RecordFiles


@pytest.fixture(scope="module")
def docid_record_type_endpoint():
    """Provide configuration for `recid` endpoint."""
    docid = deepcopy(RECORDS_REST_ENDPOINTS["recid"])
    docid["list_route"] = "/doc/"
    docid["item_route"] = "/doc/<pid(recid):pid_value>"
    return docid


@pytest.fixture()
def RecordWithBucketCreation():
    """Add _create_bucket implementation to record class."""
    from invenio_records_files.api import Record

    module_name = "test_api"
    test_api_module = ModuleType(module_name)
    test_api_module.Record = Record
    sys.modules[module_name] = test_api_module
    return Record


@pytest.fixture()
def RecordWithoutFilesCreation():
    """Add _create_bucket implementation to record class."""
    from invenio_records.api import Record as RecordWithoutFiles

    module_name = "test_api_no_files"
    test_api_module = ModuleType(module_name)
    test_api_module.RecordWithoutFiles = RecordWithoutFiles
    sys.modules[module_name] = test_api_module
    return RecordWithoutFiles


@pytest.fixture(scope="module")
def create_app(instance_path, entry_points):
    """Application factory fixture."""
    return create_api


@pytest.fixture(scope="module")
def app_config(app_config, docid_record_type_endpoint):
    """App config."""
    RECORDS_REST_ENDPOINTS.update(docid=docid_record_type_endpoint)

    # Endpoint with files support
    RECORDS_REST_ENDPOINTS["recid"]["record_class"] = RecordFiles
    RECORDS_REST_ENDPOINTS["recid"]["item_route"] = (
        "/records/<pid(recid, "
        'record_class="invenio_records_files.api.Record"):pid_value>'
    )
    RECORDS_REST_ENDPOINTS["recid"]["indexer_class"] = None
    app_config.update(
        FILES_REST_PERMISSION_FACTORY=lambda *a, **kw: type(
            "Allow", (object,), {"can": lambda self: True}
        )(),
        SECRET_KEY="CHANGE_ME",
        SQLALCHEMY_DATABASE_URI=os.environ.get("SQLALCHEMY_DATABASE_URI", "sqlite://"),
        SQLALCHEMY_TRACK_MODIFICATIONS=True,
        TESTING=True,
        RECORDS_FILES_REST_ENDPOINTS={
            "RECORDS_REST_ENDPOINTS": {
                "recid": "files",
                "docid": "nofiles",
            }
        },
        RECORDS_REST_ENDPOINTS=RECORDS_REST_ENDPOINTS,
        RECORDS_REST_DEFAULT_CREATE_PERMISSION_FACTORY=allow_all,
    )
    return app_config


@pytest.fixture()
def client(app):
    """Get test client."""
    with app.test_client() as client:
        yield client


@pytest.fixture()
def record(app, db):
    """Create a record."""
    record = {"title": "fuu"}
    record = Record.create(record)
    record.commit()
    db.session.commit()
    return record


@pytest.fixture()
def minted_record(app, db):
    """Create a test record."""
    data = {"title": "fuu"}
    with db.session.begin_nested():
        rec_uuid = uuid.uuid4()
        pid = current_pidstore.minters["recid"](rec_uuid, data)
        record = Record.create(data, id_=rec_uuid)
    return pid, record


@pytest.fixture()
def minted_record_no_bucket(app, db):
    """Create a test record."""
    data = {"title": "fuu"}
    with db.session.begin_nested():
        rec_uuid = uuid.uuid4()
        pid = current_pidstore.minters["recid"](rec_uuid, data)
        record = Record.create(data, id_=rec_uuid, with_bucket=False)
    return pid, record


@pytest.fixture()
def bucket(location, db):
    """Create a bucket."""
    b = Bucket.create()
    db.session.commit()
    return b


@pytest.fixture()
def generic_file(app, record):
    """Add a generic file to the record."""
    stream = BytesIO(b"test example")
    filename = "generic_file.txt"
    record.files[filename] = stream
    record.files.dumps()
    record.commit()
    db_.session.commit()
    return filename
