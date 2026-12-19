from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from productSystem.forms import clean_text

User = get_user_model()


class SignUpForm(UserCreationForm):
    first_name = forms.CharField(
        label="First name",
        max_length=60,
        widget=forms.TextInput(attrs={"autocomplete": "given-name", "placeholder": "Ada"}),
    )
    last_name = forms.CharField(
        label="Last name",
        max_length=60,
        required=False,
        widget=forms.TextInput(attrs={"autocomplete": "family-name", "placeholder": "Lovelace"}),
    )
    email = forms.EmailField(
        label="Email",
        max_length=254,
        widget=forms.EmailInput(attrs={"autocomplete": "email", "placeholder": "you@example.com"}),
    )

    class Meta(UserCreationForm.Meta):
        # Added this for test
        model = User    
        fields = ("first_name", "last_name", "username", "email")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].help_text = "Letters, numbers and @ . + - _ only."
        self.fields["username"].widget.attrs.update({"placeholder": "e.g. ada_l", "autocomplete": "username"})
        # Django puts the cursor in "username"; start at the first box on the page instead
        self.fields["username"].widget.attrs.pop("autofocus", None)
        self.fields["first_name"].widget.attrs["autofocus"] = True
        self.fields["password1"].widget.attrs.update({"placeholder": "At least 8 characters", "data-password-strength": ""})
        # The page shows its own checklist instead of Django's long list of password rules
        self.fields["password1"].help_text = ""
        self.fields["password2"].label = "Confirm password"
        self.fields["password2"].widget.attrs.update({"placeholder": "Type it again", "data-password-confirm": ""})
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "input")

    def clean_first_name(self):
        first_name = clean_text(self.cleaned_data["first_name"])
        if not first_name:
            raise forms.ValidationError("Tell us your first name.")
        return first_name

    def clean_last_name(self):
        return clean_text(self.cleaned_data.get("last_name"))

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists. Try logging in instead.")
        return email


class LoginForm(AuthenticationForm):
    """Log in with a username or an email address."""

    remember = forms.BooleanField(label="Keep me logged in", required=False, initial=True)

    error_messages = {
        "invalid_login": "That username or email and password don't match. Please try again.",
        "inactive": "This account has been deactivated.",
    }

    def __init__(self, request=None, *args, **kwargs):
        super().__init__(request, *args, **kwargs)
        username = self.fields["username"]
        username.label = "Username or email"
        username.max_length = 254
        username.widget.attrs.update({
            "class": "input",
            "placeholder": "Username or email",
            "autocomplete": "username",
            "maxlength": 254,
        })
        self.fields["password"].widget.attrs.update({
            "class": "input",
            "placeholder": "Your password",
            "autocomplete": "current-password",
        })

    def clean(self):
        login = (self.cleaned_data.get("username") or "").strip()
        if "@" in login:
            # Swap an email for its username, but only when exactly one account uses that email
            matches = list(User.objects.filter(email__iexact=login)[:2])
            if len(matches) == 1:
                self.cleaned_data["username"] = matches[0].get_username()
        return super().clean()
