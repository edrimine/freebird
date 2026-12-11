"""Opt-in read-only smoke test. Never prints or persists mailbox content."""
import os
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from outlook_assistant.common import load_config
from outlook_assistant.graph import Graph


@unittest.skipUnless(os.environ.get('OUTLOOK_LIVE_CONFIG'),'Live Graph test is opt-in only')
class LiveReadOnlyTests(unittest.TestCase):
    def test_identity_and_inbox_metadata(self):
        graph=Graph(load_config(os.environ['OUTLOOK_LIVE_CONFIG']))
        self.assertTrue(graph.verify_account())
        page=graph.get('/me/mailFolders/inbox/messages?$top=1&$select=id')
        self.assertIsInstance(page.get('value'),list)
