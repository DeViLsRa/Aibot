import unittest
from free_fallback import route,request_body
class Routing(unittest.TestCase):
    def setUp(self):
        self.calls=[]
    def local(self,p,r):
        self.calls.append("local");return {"route":"local","answer":"sample","api_cost":0}
    def cloud(self,status):
        def f(p,k):
            self.calls.append("remote")
            return ({"route":"openrouter/free","answer":"sample"},"ok") if status=="ok" else (None,status)
        return f
    def test_default_private(self):
        self.assertEqual(route("test",False,"key",remote_impl=self.cloud("ok"),local_impl=self.local)["route"],"local")
        self.assertEqual(self.calls,["local"])
    def test_missing_key(self):
        self.assertEqual(route("test",True,None,remote_impl=self.cloud("ok"),local_impl=self.local)["fallback_reason"],"credential_missing")
        self.assertEqual(self.calls,["local"])
    def test_remote_success(self):
        self.assertEqual(route("test",True,"key",remote_impl=self.cloud("ok"),local_impl=self.local)["route"],"openrouter/free")
        self.assertEqual(self.calls,["remote"])
    def test_remote_failures(self):
        for status in ["http_429","http_402","http_401","http_503","unavailable","empty_response","provider_error"]:
            self.calls=[]
            self.assertEqual(route("test",True,"key",remote_impl=self.cloud(status),local_impl=self.local)["fallback_reason"],status)
            self.assertEqual(self.calls,["remote","local"])
    def test_cost_anomaly(self):
        with self.assertRaises(RuntimeError):
            route("test",True,"key",remote_impl=self.cloud("unexpected_cost_stop"),local_impl=self.local)
        self.assertEqual(self.calls,["remote"])
    def test_input_guard(self):
        for p in ["","é"*4000,None]:
            with self.assertRaises(ValueError): route(p,True,"key",remote_impl=self.cloud("ok"),local_impl=self.local)
        self.assertEqual(self.calls,[])
    def test_pinned_free(self):
        b=request_body("test")
        self.assertEqual(b["model"],"openrouter/free")
        self.assertNotIn("models",b)
        self.assertEqual(b["provider"]["max_price"],{"prompt":0,"completion":0,"request":0})
        self.assertEqual(b["provider"]["data_collection"],"deny")
if __name__=="__main__": unittest.main()
