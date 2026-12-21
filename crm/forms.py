from django import forms
from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.forms import AuthenticationForm
from django.db.models import Q

from .models import Call, Company, Contact, Deal, Folder, Profile, Task, TeamMember

MESSAGES = {
    "required": "Bu maydonni to‘ldiring.",
    "invalid": "Qiymat noto‘g‘ri kiritilgan.",
    "invalid_choice": "Ro‘yxatdan birini tanlang.",
    "max_length": "Matn juda uzun: ko‘pi bilan %(limit_value)d ta belgi.",
    "min_value": "Qiymat kamida %(limit_value)s bo‘lsin.",
    "max_digits": "Son juda katta.",
    "max_whole_digits": "Son juda katta.",
    "max_decimal_places": "Nuqtadan keyin ko‘pi bilan 2 ta raqam bo‘lsin.",
}


def set_uzbek_errors(fields):
    for field in fields.values():
        field.error_messages.update(MESSAGES)


class OwnedModelForm(forms.ModelForm):
    """Bog'langan ro'yxatlarda faqat foydalanuvchining o'z yozuvlari chiqadi."""

    def __init__(self, *args, owner, **kwargs):
        self.owner = owner
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field, forms.ModelChoiceField):
                field.queryset = field.queryset.filter(owner=owner)
                if not field.required:
                    field.empty_label = "Tanlanmagan"
        set_uzbek_errors(self.fields)


def datetime_input():
    return forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M")


class ContactForm(OwnedModelForm):
    company_name = forms.CharField(
        label="Kompaniya", max_length=160, required=False,
        help_text="Yangi nom yozsangiz, kompaniya avtomatik qo‘shiladi.",
        widget=forms.TextInput(attrs={"list": "company-options", "autocomplete": "off"}),
    )

    class Meta:
        model = Contact
        fields = ["first_name", "last_name", "email", "phone", "position", "status", "temperature"]
        widgets = {"phone": forms.TextInput(attrs={"type": "tel", "placeholder": "+998 90 123 45 67"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk and self.instance.company:
            self.fields["company_name"].initial = self.instance.company.name
        self.datalist = Company.objects.for_user(self.owner).values_list("name", flat=True)
        self.order_fields(["first_name", "last_name", "email", "phone", "company_name", "position"])


class DealForm(OwnedModelForm):
    class Meta:
        model = Deal
        fields = ["title", "amount", "stage", "contact", "assignee", "expected_close"]
        widgets = {"expected_close": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["stage"].empty_label = None
        if not self.instance.pk:
            self.fields["stage"].initial = self.fields["stage"].queryset.first()


class TaskForm(OwnedModelForm):
    class Meta:
        model = Task
        fields = ["title", "kind", "due_at", "contact"]
        widgets = {"due_at": datetime_input()}


class CallForm(OwnedModelForm):
    duration_minutes = forms.DecimalField(
        label="Davomiyligi, daqiqa", min_value=0, max_value=600, max_digits=5, decimal_places=2, required=False,
        help_text="Faqat bo‘lib o‘tgan qo‘ng‘iroq uchun.",
        error_messages={"max_value": "Ko‘pi bilan 600 daqiqa."},
    )

    class Meta:
        model = Call
        fields = ["contact", "direction", "status", "starts_at", "note"]
        widgets = {"starts_at": datetime_input()}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["contact"].empty_label = "Kontaktni tanlang"
        if self.instance.duration_seconds:
            self.fields["duration_minutes"].initial = round(self.instance.duration_seconds / 60, 2)
        self.order_fields(["contact", "direction", "status", "starts_at", "duration_minutes", "note"])

    def clean(self):
        data = super().clean()
        minutes = data.get("duration_minutes") or 0
        if data.get("status") == Call.Status.COMPLETED:
            if not minutes and "duration_minutes" not in self.errors:
                self.add_error("duration_minutes", "Bo‘lib o‘tgan qo‘ng‘iroq davomiyligini kiriting.")
        else:
            minutes = 0
        self.instance.duration_seconds = round(minutes * 60)
        return data


class UniqueNameForm(OwnedModelForm):
    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        same = self._meta.model.objects.for_user(self.owner).filter(name__iexact=name).exclude(pk=self.instance.pk)
        if same.exists():
            raise forms.ValidationError("Bunday nom allaqachon mavjud.")
        return name


class FolderForm(UniqueNameForm):
    class Meta:
        model = Folder
        fields = ["name"]


class TeamMemberForm(OwnedModelForm):
    class Meta:
        model = TeamMember
        fields = ["name", "role"]


class ConversationForm(forms.Form):
    contact = forms.ModelChoiceField(label="Kontakt", queryset=Contact.objects.none(), empty_label="Kontaktni tanlang")

    def __init__(self, *args, owner, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["contact"].queryset = Contact.objects.for_user(owner)
        set_uzbek_errors(self.fields)


# --- Hisob ---------------------------------------------------------------------


class EmailField(forms.EmailField):
    """Email login sifatida ham ishlatiladi, shuning uchun kichik harfga keltiriladi."""

    default_error_messages = {"invalid": "Email manzilini to‘g‘ri kiriting."}

    def __init__(self, **kwargs):
        super().__init__(max_length=150, label="Email", **kwargs)
        self.widget.attrs.update({"autocomplete": "email", "placeholder": "siz@kompaniya.uz"})

    def clean(self, value):
        return super().clean(value).lower()


def email_taken(email, exclude=None):
    users = get_user_model().objects.filter(Q(username__iexact=email) | Q(email__iexact=email))
    return users.exclude(pk=exclude.pk if exclude else None).exists()


class SignupForm(forms.Form):
    name = forms.CharField(label="Ism va familiya", max_length=150,
                           widget=forms.TextInput(attrs={"autocomplete": "name", "placeholder": "Ism Familiya"}))
    email = EmailField()
    password = forms.CharField(label="Parol", max_length=128, strip=False,
                               widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("name", "password"):
            set_uzbek_errors({name: self.fields[name]})
        self.fields["email"].error_messages["required"] = MESSAGES["required"]

    def clean_email(self):
        email = self.cleaned_data["email"]
        if email_taken(email):
            raise forms.ValidationError("Bu email bilan hisob ochilgan.")
        return email

    def clean(self):
        data = super().clean()
        if data.get("password"):
            first, _, last = data.get("name", "").partition(" ")
            user = get_user_model()(
                first_name=first, last_name=last, email=data.get("email", ""), username=data.get("email", "")
            )
            try:
                password_validation.validate_password(data["password"], user)
            except forms.ValidationError as error:
                self.add_error("password", error)
        return data


class LoginForm(AuthenticationForm):
    error_messages = {
        "invalid_login": "Email yoki parol noto‘g‘ri.",
        "inactive": "Bu hisob o‘chirib qo‘yilgan.",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # type="text": createsuperuser bilan ochilgan (emailsiz) loginlar ham kira olsin
        self.fields["username"].label = "Email"
        self.fields["username"].widget.attrs.update(
            {"placeholder": "siz@kompaniya.uz", "inputmode": "email", "autofocus": False}
        )
        self.fields["password"].label = "Parol"
        set_uzbek_errors(self.fields)

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        return username.lower() if "@" in username else username


class ProfileForm(forms.Form):
    name = forms.CharField(label="Ism va familiya", max_length=150)
    email = EmailField()
    quarter_target = Profile._meta.get_field("quarter_target").formfield(label="Choraklik savdo maqsadi (USD)")

    def __init__(self, *args, user, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        for name in ("name", "quarter_target"):
            set_uzbek_errors({name: self.fields[name]})
        self.fields["email"].error_messages["required"] = MESSAGES["required"]

    def clean_email(self):
        email = self.cleaned_data["email"]
        if email_taken(email, exclude=self.user):
            raise forms.ValidationError("Bu email band.")
        return email


class PasswordForm(forms.Form):
    old_password = forms.CharField(label="Joriy parol", strip=False,
                                   widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}))
    new_password = forms.CharField(label="Yangi parol", max_length=128, strip=False,
                                   help_text="Kamida 8 ta belgi, katta va kichik harf hamda raqam.",
                                   widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))

    def __init__(self, *args, user, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        set_uzbek_errors(self.fields)

    def clean_old_password(self):
        password = self.cleaned_data["old_password"]
        if not self.user.check_password(password):
            raise forms.ValidationError("Joriy parol noto‘g‘ri.")
        return password

    def clean_new_password(self):
        password = self.cleaned_data["new_password"]
        password_validation.validate_password(password, self.user)
        return password
