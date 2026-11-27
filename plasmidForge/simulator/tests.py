# exemple de test

from django.test import TestCase
from django.urls import reverse


class AccueilTest(TestCase):

    def test_home_contains_navigation_links(self):
        """Vérifie la présence des liens de navigation."""
        response = self.client.get(reverse("simulator-home"))

        self.assertContains(response, reverse("simulate-campagne"))
        self.assertContains(response, reverse("simulator-find-templates"))
        self.assertContains(response, reverse("plasmid-collections"))
        self.assertContains(response, reverse("see-correspondance"))
        self.assertContains(response, reverse("simulator-find-plasmid"))
        self.assertContains(response, reverse("televersement"))