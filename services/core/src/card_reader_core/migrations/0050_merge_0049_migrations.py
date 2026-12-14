from __future__ import annotations

from collections.abc import Sequence

from django.db import migrations
from django.db.migrations.operations.base import Operation


class Migration(migrations.Migration):
    dependencies = [
        ("card_reader_core", "0049_alter_tts_card_sheet_layout_version"),
        ("card_reader_core", "0049_worker_heartbeat"),
    ]

    operations: Sequence[Operation] = []
