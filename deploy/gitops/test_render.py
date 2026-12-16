import unittest
from render import APP, REPO, render


class TestGitOps(unittest.TestCase):
    sha = "a" * 40
    img = "registry.example.org/portfolio/app@sha256:" + "b" * 64

    def resources(self, profile):
        return render(self.sha, self.img, self.img, "portfolio-test", profile, "argocd")["items"]

    def test_git_and_namespace_are_scoped(self):
        project, app = self.resources("lab")
        self.assertEqual(project["spec"]["sourceRepos"], [REPO])
        self.assertEqual(project["spec"]["destinations"], [app["spec"]["destination"]])
        self.assertEqual(project["spec"]["clusterResourceWhitelist"], [])
        self.assertNotIn({"group": "", "kind": "Secret"}, project["spec"]["namespaceResourceWhitelist"])
        self.assertNotIn("automated", app["spec"]["syncPolicy"])
        self.assertNotIn("finalizers", app["metadata"])
        self.assertEqual(app["spec"]["source"]["targetRevision"], self.sha)
        self.assertEqual(app["spec"]["source"]["helm"]["releaseName"], APP)

    def test_scale_is_explicit(self):
        self.assertNotIn("valueFiles", self.resources("lab")[1]["spec"]["source"]["helm"])
        self.assertEqual(self.resources("scale")[1]["spec"]["source"]["helm"]["valueFiles"], ["values-scale.yaml"])

    def test_mutable_inputs_are_rejected(self):
        for branch, image, ns in [("main", self.img, "test"),
                                   (self.sha, "registry.example.org/portfolio/app:latest", "test"),
                                   (self.sha, self.img, "kube-system")]:
            with self.subTest(branch=branch, image=image, namespace=ns), self.assertRaises(ValueError):
                render(branch, image, self.img, ns, "lab", "argocd")


if __name__ == "__main__":
    unittest.main()
