from django import forms
from django.core.validators import FileExtensionValidator

from accounts.models import User
from felial.models import Felial

from .access import LEAD_SOURCES, LEAD_TOPICS
from .models import Record
from .status_utils import get_status_choices_for_user


def _status_variants(value):
    variants = {value}
    try:
        variants.add(value.encode("utf-8").decode("cp1251"))
    except Exception:
        pass
    try:
        variants.add(value.encode("cp1251").decode("utf-8"))
    except Exception:
        pass
    return variants


def _tenant_user_queryset(user, status, company_id=None):
    queryset = User.objects.filter(
        status__in=list(_status_variants(status)),
        is_active=True,
    )
    tenant_id = company_id or getattr(user, "companys_id", None)
    if tenant_id:
        queryset = queryset.filter(companys_id=tenant_id)
    return queryset.order_by("username")


class AddRecordForm(forms.ModelForm):
    status = forms.ChoiceField(
        widget=forms.Select(attrs={"class": "form-select"}),
        label="Статус заявки",
        choices=(),
    )

    type = forms.ChoiceField(
        widget=forms.Select(attrs={"class": "form-select"}),
        label="Тематика",
        choices=tuple((topic, topic) for topic in LEAD_TOPICS),
    )

    where = forms.ChoiceField(
        widget=forms.Select(attrs={"class": "form-select"}),
        label="Источник",
        choices=tuple((source, source) for source in LEAD_SOURCES),
    )

    felial = forms.ModelChoiceField(
        widget=forms.Select(attrs={"class": "form-select", "style": "width: 181px;"}),
        queryset=Felial.objects.none(),
        initial=0,
        label="Филиал",
    )

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop("user", None)
        super().__init__(*args, **kwargs)
        self.fields["status"].choices = get_status_choices_for_user(self.user)
        if self.user and self.user.companys_id:
            self.fields["felial"].queryset = Felial.objects.filter(companys=self.user.companys_id)
        if self.user and self.user.status == "Администратор":
            self.fields["assign_operator"] = forms.ModelChoiceField(
                queryset=_tenant_user_queryset(self.user, "Оператор"),
                required=False,
                empty_label="Не прикреплять",
                label="Прикрепить оператора",
                widget=forms.Select(attrs={"class": "form-select"}),
            )
            self.fields["assign_lawyer"] = forms.ModelChoiceField(
                queryset=_tenant_user_queryset(self.user, "Юрист первичник"),
                required=False,
                empty_label="Не прикреплять",
                label="Прикрепить юриста",
                widget=forms.Select(attrs={"class": "form-select"}),
            )
            self.fields["assign_representative"] = forms.ModelChoiceField(
                queryset=_tenant_user_queryset(self.user, "Представитель"),
                required=False,
                empty_label="Не прикреплять",
                label="Прикрепить представителя",
                widget=forms.Select(attrs={"class": "form-select"}),
            )
            self.fields["send_to_work"] = forms.BooleanField(
                required=False,
                label="Передать в работу",
                widget=forms.CheckboxInput(attrs={"class": "form-check-input"}),
            )

    class Meta:
        model = Record
        fields = ["name", "description", "phone", "email", "birth_date", "social_links", "status", "type", "where", "felial"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control", "label": "Your name"}),
            "description": forms.Textarea(
                attrs={"class": "form-control", "cols": "40", "rows": "5", "maxlength": "1000"}
            ),
            "phone": forms.TextInput(attrs={"class": "form-control"}),
            "email": forms.EmailInput(attrs={"class": "form-control"}),
            "birth_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "social_links": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
        }
        labels = {
            "name": "Имя",
            "description": "Описание",
            "phone": "Телефон",
            "email": "Почта",
            "birth_date": "Дата рождения",
            "social_links": "Соц. сети",
            "status": "Статус",
            "type": "Тип заявки",
            "employees_KC": "Оператор",
            "employees_UPP": "Юрист",
            "employees_REP": "Представитель",
            "where": "Источник",
            "felial": "Филиал",
        }


class StatusForm(forms.ModelForm):
    status = forms.ChoiceField(label="Статус заявки", choices=())

    def __init__(self, *args, **kwargs):
        user = kwargs.pop("user", None)
        super().__init__(*args, **kwargs)
        self.fields["status"].choices = get_status_choices_for_user(user)

    class Meta:
        model = Record
        fields = ["status"]
        labels = {"status": "Статус заявки"}


class TopicForm(forms.ModelForm):
    type = forms.ChoiceField(
        label="Тематика заявки",
        choices=tuple((topic, topic) for topic in LEAD_TOPICS),
    )

    class Meta:
        model = Record
        fields = ["type"]
        labels = {"type": "Тематика заявки"}


class Employees_KCForm(forms.ModelForm):
    employees_KC = forms.ModelChoiceField(
        queryset=User.objects.none(),
        widget=forms.Select(attrs={"class": "form-select", "style": "margin-bottom: 12px;"}),
        label="",
    )

    def __init__(self, *args, **kwargs):
        user = kwargs.pop("user", None)
        company_id = kwargs.pop("company_id", None) or getattr(kwargs.get("instance"), "companys_id", None)
        super().__init__(*args, **kwargs)
        self.fields["employees_KC"].queryset = _tenant_user_queryset(user, "Оператор", company_id=company_id)

    class Meta:
        model = Record
        fields = ["employees_KC"]


class Employees_UPPForm(forms.ModelForm):
    employees_UPP = forms.ModelChoiceField(
        queryset=User.objects.none(),
        widget=forms.Select(attrs={"class": "form-select", "style": "margin-bottom: 12px;"}),
        label="",
    )

    def __init__(self, *args, **kwargs):
        user = kwargs.pop("user", None)
        company_id = kwargs.pop("company_id", None) or getattr(kwargs.get("instance"), "companys_id", None)
        super().__init__(*args, **kwargs)
        self.fields["employees_UPP"].queryset = _tenant_user_queryset(user, "Юрист первичник", company_id=company_id)

    class Meta:
        model = Record
        fields = ["employees_UPP"]

    def save(self, commit=True):
        record = super().save(commit=False)
        lawyer = self.cleaned_data.get("employees_UPP")
        record.lawyer = lawyer
        record.employees_UPP = lawyer.username if lawyer else "Не прикреплён"
        if commit:
            record.save()
        return record


class Employees_REPForm(forms.ModelForm):
    employees_REP = forms.ModelChoiceField(
        queryset=User.objects.none(),
        widget=forms.Select(attrs={"class": "form-select", "style": "margin-bottom: 12px;"}),
        label="",
    )

    def __init__(self, *args, **kwargs):
        user = kwargs.pop("user", None)
        company_id = kwargs.pop("company_id", None) or getattr(kwargs.get("instance"), "companys_id", None)
        super().__init__(*args, **kwargs)
        self.fields["employees_REP"].queryset = _tenant_user_queryset(user, "Представитель", company_id=company_id)

    class Meta:
        model = Record
        fields = ["employees_REP"]

    def save(self, commit=True):
        record = super().save(commit=False)
        representative = self.cleaned_data.get("employees_REP")
        record.representative_user = representative
        record.employees_REP = (
            representative.username if representative else "Не прикреплён"
        )
        if commit:
            record.save()
        return record


class MultipleFileInput(forms.FileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput())
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single_file_clean = super().clean
        extension_validator = FileExtensionValidator(allowed_extensions=["pdf", "doc", "docx"])
        if isinstance(data, (list, tuple)):
            cleaned_files = [single_file_clean(file, initial) for file in data]
            for file in cleaned_files:
                extension_validator(file)
            return cleaned_files
        cleaned_file = single_file_clean(data, initial)
        extension_validator(cleaned_file)
        return [cleaned_file]


class FileUploadForm(forms.Form):
    file = MultipleFileField(label="", widget=MultipleFileInput(attrs={"class": "file"}))


class ExcelUploadForm(forms.Form):
    file = forms.FileField(
        label="Excel-файл",
        validators=[FileExtensionValidator(allowed_extensions=["xlsx"])],
        widget=forms.ClearableFileInput(attrs={"class": "form-control", "accept": ".xlsx"}),
    )


class RecordEditForm(forms.ModelForm):
    class Meta:
        model = Record
        fields = ["name", "description", "phone", "email", "birth_date", "social_links"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 5, "maxlength": "1000"}),
            "phone": forms.TextInput(attrs={"class": "form-control"}),
            "email": forms.EmailInput(attrs={"class": "form-control"}),
            "birth_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "social_links": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
        }
        labels = {
            "name": "Имя",
            "description": "Описание",
            "phone": "Телефон",
            "email": "Почта",
            "birth_date": "Дата рождения",
            "social_links": "Соц. сети",
        }


class BulkSmsForm(forms.Form):
    message = forms.CharField(
        label="Текст сообщения",
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 4,
                "placeholder": "Введите текст SMS для выбранных клиентов",
            }
        ),
    )


class RecordCommentForm(forms.ModelForm):
    class Meta:
        model = Record
        fields = ["work_comment"]
        widgets = {
            "work_comment": forms.Textarea(attrs={"class": "form-control", "rows": 5}),
        }
        labels = {
            "work_comment": "Комментарии ЮПП",
        }


class RecordCommentKCForm(forms.ModelForm):
    class Meta:
        model = Record
        fields = ["work_comment_kc"]
        widgets = {
            "work_comment_kc": forms.Textarea(attrs={"class": "form-control", "rows": 5}),
        }
        labels = {
            "work_comment_kc": "Комментарии КЦ",
        }


class RecordCommentOPForm(forms.ModelForm):
    class Meta:
        model = Record
        fields = ["work_comment_op"]
        widgets = {
            "work_comment_op": forms.Textarea(attrs={"class": "form-control", "rows": 5}),
        }
        labels = {
            "work_comment_op": "Комментарии ОП",
        }
