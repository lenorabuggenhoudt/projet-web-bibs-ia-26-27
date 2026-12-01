from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.conf import settings
from django.contrib.auth.hashers import make_password, check_password

# On se base sur le User de Django et on le modifie pour mettre en PK l'email


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Email adress is mandatory")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra_fields)
        user.set_password(password)          # hashes the password (security)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_staff", True)
        return self.create_user(email, password, **extra_fields)

class User(AbstractBaseUser, PermissionsMixin):
    last_name = models.CharField(max_length=20)
    first_name = models.CharField(max_length=20)
    email = models.EmailField(max_length=50, primary_key=True)  # PK = email
    is_superuser = models.BooleanField(default=False)           # Django admin
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)                # required to access /admin

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["last_name", "first_name"]

    def __str__(self):
        return f"{self.first_name} {self.last_name}"

# ------------------------------ Option : Team -------------------------------------
# N'hérite pas de l'User de base de Django donc façon de gérer les mdp un peu différente
class Team(models.Model):
    name_team = models.CharField(max_length=50)
    leader = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="led_teams"
    )
    password = models.CharField(max_length=128)

    # gestion du password, sera conservé hashed
    def set_password(self, raw_password):
        self.password = make_password(raw_password)

    def check_password(self, raw_password):
        return check_password(raw_password, self.password)

    def __str__(self):
        return self.name_team

    # gestion règles d'unicité
    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["name_team", "leader"],
                name="unique_team_name_per_leader"
            )
        ]

class UserTeam(models.Model) :
    team = models.ForeignKey(Team, on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    pk = models.CompositePrimaryKey("user", "team")
