"""Account isolation and historical report regression tests."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch
import json

from src.web.accounts import AccountStore, AccountError, make_entry
from src.web.auth import DEMO_USERNAME, DEMO_PASSWORD
from src.web.library import account_actions, open_report


def example(claim, *args):
    return ("<section>Verdict and rings</section>", "English", "Yes", "Supported",
            "Low", "Clinical summary", "[Study](https://example.org/paper)", "Disclaimer",
            {"claim":claim, "evidence":[{"rank":1,"passage":"Trial findings"}]},
            [], {"entries":[{"settings":"private-hash"}]})


class TestAccounts(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)/"test.sqlite3"
        self.store = AccountStore(self.path)
        self.password = "Temp-test-pass-8209"
        self.email = "a@example.org"
        self.store.signup(self.email, self.password, self.password)
        self.user = self.store.login(self.email, self.password)

    def test_registration_and_passwords(self):
        for args in [("bad",self.password,self.password),(DEMO_USERNAME,self.password,self.password),
                     (self.email,"weak","weak"),(self.email,self.password,"other")]:
            with self.assertRaises(AccountError):
                self.store.signup(*args)
        self.store.signup(self.email,"another-password","another-password")
        with self.assertRaises(AccountError):
            self.store.login(self.email,"another-password")
        self.assertEqual(self.store.login(self.email.upper(),self.password),self.user)
        self.assertNotIn(self.password.encode(),self.path.read_bytes())

    def test_history_reopens_full_page_without_retrieving_or_persisting_keys(self):
        verify = Mock(side_effect=example)
        login,logout,_,check,remove,clear = account_actions(self.store,"Curated",verify,verify)
        result = check(self.user,[],True,"Example claim","Live","google-secret","gemini-secret",{})
        reopened = AccountStore(self.path).history(self.user)
        self.assertEqual(len(reopened),1)
        report = open_report(self.user,reopened,reopened[0]["id"])
        self.assertEqual(tuple(report[:9]),tuple(result[:9]))
        self.assertEqual(report[9:13],([],{},"Example claim","Live"))
        self.assertEqual(report[13]["selected"],"evidence")
        self.assertEqual(verify.call_count,1)
        self.assertNotIn("private-hash",json.dumps(reopened))
        self.assertNotIn("secret",json.dumps(reopened))
        self.assertEqual(len(login(self.email,self.password)),len(logout()))
        self.assertIsNone(logout()[0])
        self.assertEqual(logout()[7],[])
        check(self.user,reopened,False,"Temporary","Curated","","",{})
        self.assertEqual(self.store.history(self.user),reopened)
        self.store.signup("b@example.org",self.password,self.password)
        other = self.store.login("b@example.org",self.password)
        self.store.delete(other,reopened[0]["id"])
        self.assertEqual(self.store.history(other),[])
        self.assertEqual(self.store.history(self.user),reopened)
        remove(self.user,reopened,reopened[0]["id"])
        self.assertEqual(self.store.history(self.user),[])

    def test_retention_and_demo(self):
        for i in range(22):
            record=make_entry("Repeated claim","Live",example(str(i)))
            self.store.save(self.user,record)
        self.assertEqual(len(self.store.history(self.user)),20)
        self.assertEqual(self.store.history(self.user)[0]["context"]["claim"],"21")
        demo=self.store.login(DEMO_USERNAME,DEMO_PASSWORD)
        self.store.save(demo,make_entry("demo","Live",example("demo")))
        self.assertEqual(self.store.history(demo),[])
        self.store.delete(self.user)
        self.assertFalse(self.store.history(self.user))

    def test_cloud_uses_signed_in_identity(self):
        cloud=AccountStore(url="https://example.org",key="publishable")
        with patch.object(cloud,"request",side_effect=[{"access_token":"test","user":{"id":"abc"}},{},[],{}]) as call:
            user=cloud.login(self.email,self.password)
            cloud.save(user,make_entry("Example","Live",example("Example")))
            cloud.history(user)
            cloud.delete(user)
            self.assertEqual(call.call_args_list[1].args[1]["user_id"],"abc")
            for item in call.call_args_list[1:]:
                self.assertEqual(item.kwargs["token"],"test")
            self.assertEqual(call.call_args.kwargs["params"],{"user_id":"eq.abc"})
