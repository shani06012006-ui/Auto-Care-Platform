from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import User, UserRole

VALID_REGISTRATION = {
    "full_name": "Test Customer",
    "email": "customer1@example.com",
    "phone": "+91 98765 43210",
    "address": "Main Road, Payyanur, Kerala",
    "password": "StrongPass123",
    "confirm_password": "StrongPass123",
}


class AuthApiTests(APITestCase):

    def register(self, data=None):
        return self.client.post(
            reverse("register"), data or VALID_REGISTRATION, format="json"
        )

    def login(self, email=None, password="StrongPass123"):
        return self.client.post(
            reverse("login"),
            {"email": email or VALID_REGISTRATION["email"], "password": password},
            format="json",
        )

    # --- Registration -----------------------------------------------------

    def test_register_creates_customer_with_hashed_password(self):
        response = self.register()

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        user = User.objects.get(email=VALID_REGISTRATION["email"])
        self.assertEqual(user.role, UserRole.CUSTOMER)
        self.assertNotEqual(user.password, VALID_REGISTRATION["password"])
        self.assertTrue(user.check_password(VALID_REGISTRATION["password"]))
        self.assertNotIn("password", response.data["user"])

    def test_register_ignores_role_sent_by_client(self):
        response = self.register({**VALID_REGISTRATION, "role": "admin"})

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(User.objects.get().role, UserRole.CUSTOMER)

    def test_register_rejects_mismatched_passwords(self):
        response = self.register(
            {**VALID_REGISTRATION, "confirm_password": "DifferentPass123"}
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("confirm_password", response.data)

    def test_register_rejects_duplicate_email(self):
        self.register()
        response = self.register()

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", response.data)

    def test_register_rejects_weak_password(self):
        response = self.register(
            {**VALID_REGISTRATION, "password": "short", "confirm_password": "short"}
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("password", response.data)

    def test_register_rejects_invalid_phone(self):
        response = self.register({**VALID_REGISTRATION, "phone": "abc"})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("phone", response.data)

    # --- Login ------------------------------------------------------------

    def test_login_returns_tokens_and_user_profile(self):
        self.register()
        response = self.login()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)
        self.assertEqual(response.data["user"]["role"], UserRole.CUSTOMER)

    def test_login_with_wrong_password_fails(self):
        self.register()
        response = self.login(password="WrongPass999")

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_inactive_user_cannot_login(self):
        self.register()
        User.objects.filter(email=VALID_REGISTRATION["email"]).update(is_active=False)

        response = self.login()
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    # --- Current user -------------------------------------------------------

    def test_me_requires_authentication(self):
        response = self.client.get(reverse("me"))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_me_returns_logged_in_user(self):
        self.register()
        access = self.login().data["access"]

        response = self.client.get(
            reverse("me"), HTTP_AUTHORIZATION=f"Bearer {access}"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["email"], VALID_REGISTRATION["email"])
        self.assertNotIn("password", response.data)

    # --- Refresh and logout -----------------------------------------------------

    def test_refresh_returns_new_tokens_and_blocks_old_refresh_token(self):
        self.register()
        old_refresh = self.login().data["refresh"]

        response = self.client.post(
            reverse("token_refresh"), {"refresh": old_refresh}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)

        # Reusing the old refresh token must now fail (rotation and blacklisting)
        reuse = self.client.post(
            reverse("token_refresh"), {"refresh": old_refresh}, format="json"
        )
        self.assertEqual(reuse.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_logout_blacklists_refresh_token(self):
        self.register()
        tokens = self.login().data

        response = self.client.post(
            reverse("logout"),
            {"refresh": tokens["refresh"]},
            format="json",
            HTTP_AUTHORIZATION=f"Bearer {tokens['access']}",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        after = self.client.post(
            reverse("token_refresh"), {"refresh": tokens["refresh"]}, format="json"
        )
        self.assertEqual(after.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_logout_requires_authentication(self):
        response = self.client.post(reverse("logout"), {"refresh": "x"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)