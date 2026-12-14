from django import forms
from django.utils.translation import gettext_lazy as _

from . import bd_locations
from .models import (
    AdminProfile,
    Application,
    GuardianProfile,
    Profile,
    Review,
    SupportTicket,
    TuitionJobPost,
    TutorProfile,
)


def _clean_geo(cleaned, fields=('division', 'district', 'upazila', 'ward_union', 'area'), area_field='area', strict_area=True):
    """Canonicalise + validate a structured geo path present in cleaned_data."""
    values = {f: (cleaned.get(f) or '').strip() for f in fields}
    geo_values = {k: values.get(k, '') for k in ('division', 'district', 'upazila', 'ward_union')}
    geo_values['area'] = (cleaned.get(area_field) or '').strip()
    if not any(geo_values.values()):
        return values
    if not strict_area and not any(geo_values[k] for k in ('division', 'district', 'upazila', 'ward_union')):
        # Free-text area only (legacy profile behaviour) - no cascade to validate.
        return values
    canon = bd_locations.canonicalise(**geo_values)
    for key in fields:
        if key == area_field:
            cleaned[key] = canon['area']
        elif key in canon:
            cleaned[key] = canon[key]
    errors = bd_locations.validate_path(**canon)
    if errors:
        raise forms.ValidationError(errors)
    return values


def validate_bangladeshi_phone(phone: str) -> str:
    """Validate and normalize Bangladeshi phone number.
    Accepts: 01XXXXXXXXX (11 digits) or +8801XXXXXXXXX (13 chars with +880)
    Returns normalized 11-digit format: 01XXXXXXXXX
    Only validates if phone appears to be a real attempt (>=10 digits after normalization).
    """
    if not phone:
        return phone
    phone = phone.strip()
    # Handle +880 prefix
    if phone.startswith('+880'):
        phone = '0' + phone[4:]  # +88017... -> 017...
    # Handle 880 prefix (without +)
    elif phone.startswith('880'):
        phone = '0' + phone[3:]
    # Only validate if it looks like a real phone number attempt (>=10 digits)
    # This allows dummy/test data like "+8801911" to pass through
    if len(phone) >= 10:
        if not phone.isdigit():
            raise forms.ValidationError(_("Phone number must contain only digits."))
        if len(phone) != 11:
            raise forms.ValidationError(_("Phone number must be exactly 11 digits (Bangladeshi format)."))
        if not phone.startswith('01'):
            raise forms.ValidationError(_("Phone number must start with 01 (Bangladeshi mobile prefix)."))
    return phone


class TutorProfileForm(forms.ModelForm):
    """Validates and updates a Tutor's personal and academic profile fields."""

    class Meta:
        model = TutorProfile
        fields = [
            'gender',
            'phone_number',
            'email_contact',
            'expected_salary',
            'city',
            'current_area',
            'division',
            'district',
            'upazila',
            'ward_union',
            'preferred_area',
            'avatar_url',
            'cv_url',
            'institution',
            'academic_year',
            'expertise',
            'education_background',
            'masters_dept',
            'masters_univ',
            'masters_cgpa',
            'masters_passing_year',
            'honours_dept',
            'honours_univ',
            'honours_cgpa',
            'honours_passing_year',
            'hsc_group',
            'hsc_result',
            'hsc_passing_year',
            'hsc_college',
            'ssc_group',
            'ssc_result',
            'ssc_passing_year',
            'ssc_school',
            'medium',
        ]

    def clean(self):
        cleaned = super().clean()
        _clean_geo(
            cleaned,
            fields=('division', 'district', 'upazila', 'ward_union', 'preferred_area'),
            area_field='preferred_area',
            strict_area=False,
        )
        # Keep legacy free-text fields in sync with the structured cascade.
        if cleaned.get('district'):
            cleaned['city'] = cleaned['district']
        if cleaned.get('preferred_area'):
            cleaned['current_area'] = cleaned['preferred_area']
        self._validate_education_sections(cleaned)
        return cleaned

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from datetime import date

        current_year = date.today().year
        past_years = [('', '---------')] + [(y, y) for y in range(current_year, 1979, -1)]
        expected_years = [('', '---------')] + [
            (y, y) for y in range(current_year + 6, 1979, -1)
        ]
        for field_name in ('ssc_passing_year', 'hsc_passing_year'):
            self.fields[field_name].widget = forms.Select(choices=past_years)
        for field_name in ('honours_passing_year', 'masters_passing_year'):
            self.fields[field_name].widget = forms.Select(choices=expected_years)
        for field_name in ('ssc_result', 'hsc_result', 'honours_cgpa', 'masters_cgpa'):
            if field_name in self.fields:
                self.fields[field_name].widget.attrs.update({'inputmode': 'decimal'})

    def _validate_education_sections(self, cleaned):
        """Education sections are all-or-nothing when started."""

        def present(field):
            value = cleaned.get(field)
            return value is not None and str(value).strip() != ''

        sections = (
            ('SSC', ('ssc_group', 'ssc_result', 'ssc_passing_year', 'ssc_school')),
            ('HSC', ('hsc_group', 'hsc_result', 'hsc_passing_year', 'hsc_college')),
            ('Honours', ('honours_dept', 'honours_univ', 'honours_cgpa', 'honours_passing_year')),
            ('Masters', ('masters_dept', 'masters_univ', 'masters_cgpa', 'masters_passing_year')),
        )
        for label, fields in sections:
            missing = [f for f in fields if not present(f)]
            if missing and len(missing) < len(fields):
                raise forms.ValidationError(
                    _("Please complete every %(section)s field, or clear the whole %(section)s section.")
                    % {'section': label}
                )
        ssc_year = cleaned.get('ssc_passing_year')
        hsc_year = cleaned.get('hsc_passing_year')
        honours_year = cleaned.get('honours_passing_year')
        masters_year = cleaned.get('masters_passing_year')
        if ssc_year and hsc_year and hsc_year < ssc_year:
            raise forms.ValidationError(_("HSC passing year cannot be earlier than SSC passing year."))
        if honours_year and masters_year and masters_year < honours_year:
            raise forms.ValidationError(_("Masters passing year cannot be earlier than Honours passing year."))

    def clean_phone_number(self):
        return validate_bangladeshi_phone(self.cleaned_data.get('phone_number'))

    def clean_email_contact(self):
        email = self.cleaned_data.get('email_contact')
        if email:
            email = email.strip().lower()
        return email

    def clean_expected_salary(self):
        salary = self.cleaned_data.get('expected_salary')
        if salary is None:
            return 0
        if salary < 0:
            raise forms.ValidationError(_("Expected salary cannot be negative."))
        return salary

    def clean_institution(self):
        institution = self.cleaned_data.get('institution')
        if institution:
            institution = institution.strip()
            if len(institution) > 200:
                raise forms.ValidationError(_("Institution name cannot exceed 200 characters."))
        return institution

    def clean_expertise(self):
        expertise = self.cleaned_data.get('expertise')
        if expertise:
            expertise = expertise.strip()
            if len(expertise) > 500:
                raise forms.ValidationError(_("Expertise description cannot exceed 500 characters."))
        return expertise

    def clean_academic_year(self):
        year = self.cleaned_data.get('academic_year')
        if year:
            year = year.strip()
            if len(year) > 20:
                raise forms.ValidationError(_("Academic year cannot exceed 20 characters."))
        return year

    def clean_masters_dept(self):
        dept = self.cleaned_data.get('masters_dept')
        if dept:
            dept = dept.strip()
            if len(dept) > 100:
                raise forms.ValidationError(_("Masters department cannot exceed 100 characters."))
        return dept

    def clean_masters_univ(self):
        univ = self.cleaned_data.get('masters_univ')
        if univ:
            univ = univ.strip()
            if len(univ) > 200:
                raise forms.ValidationError(_("Masters university cannot exceed 200 characters."))
        return univ

    def clean_honours_dept(self):
        dept = self.cleaned_data.get('honours_dept')
        if dept:
            dept = dept.strip()
            if len(dept) > 100:
                raise forms.ValidationError(_("Honours department cannot exceed 100 characters."))
        return dept

    def clean_honours_univ(self):
        univ = self.cleaned_data.get('honours_univ')
        if univ:
            univ = univ.strip()
            if len(univ) > 200:
                raise forms.ValidationError(_("Honours university cannot exceed 200 characters."))
        return univ

    def clean_hsc_group(self):
        group = self.cleaned_data.get('hsc_group')
        if group:
            group = group.strip()
            if len(group) > 50:
                raise forms.ValidationError(_("HSC group cannot exceed 50 characters."))
        return group

    def clean_hsc_result(self):
        result = self.cleaned_data.get('hsc_result')
        if result is not None and (result < 0 or result > 5):
            raise forms.ValidationError(_("HSC GPA must be between 0.00 and 5.00."))
        return result

    def clean_ssc_result(self):
        result = self.cleaned_data.get('ssc_result')
        if result is not None and (result < 0 or result > 5):
            raise forms.ValidationError(_("SSC GPA must be between 0.00 and 5.00."))
        return result

    def clean_honours_cgpa(self):
        cgpa = self.cleaned_data.get('honours_cgpa')
        if cgpa is not None and (cgpa < 0 or cgpa > 4):
            raise forms.ValidationError(_("Honours CGPA must be between 0.00 and 4.00."))
        return cgpa

    def clean_masters_cgpa(self):
        cgpa = self.cleaned_data.get('masters_cgpa')
        if cgpa is not None and (cgpa < 0 or cgpa > 4):
            raise forms.ValidationError(_("Masters CGPA must be between 0.00 and 4.00."))
        return cgpa

    def clean_hsc_college(self):
        college = self.cleaned_data.get('hsc_college')
        if college:
            college = college.strip()
            if len(college) > 200:
                raise forms.ValidationError(_("HSC college cannot exceed 200 characters."))
        return college

    def clean_ssc_group(self):
        group = self.cleaned_data.get('ssc_group')
        if group:
            group = group.strip()
            if len(group) > 50:
                raise forms.ValidationError(_("SSC group cannot exceed 50 characters."))
        return group

    def clean_ssc_school(self):
        school = self.cleaned_data.get('ssc_school')
        if school:
            school = school.strip()
            if len(school) > 200:
                raise forms.ValidationError(_("SSC school cannot exceed 200 characters."))
        return school

    def clean_medium(self):
        medium = self.cleaned_data.get('medium')
        if medium:
            medium = medium.strip()
            if len(medium) > 50:
                raise forms.ValidationError(_("Medium cannot exceed 50 characters."))
        return medium


class GuardianProfileForm(forms.ModelForm):
    """Validates and updates Guardian contact and location details."""

    class Meta:
        model = GuardianProfile
        fields = ['phone_number', 'city', 'area', 'bio', 'division', 'district', 'upazila', 'ward_union']

    def clean(self):
        cleaned = super().clean()
        _clean_geo(
            cleaned,
            fields=('division', 'district', 'upazila', 'ward_union', 'area'),
            area_field='area',
            strict_area=False,
        )
        if cleaned.get('district'):
            cleaned['city'] = cleaned['district']
        return cleaned

    def clean_phone_number(self):
        return validate_bangladeshi_phone(self.cleaned_data.get('phone_number'))

    def clean_city(self):
        city = self.cleaned_data.get('city')
        if city:
            city = city.strip()
            if len(city) > 100:
                raise forms.ValidationError(_("City name cannot exceed 100 characters."))
        return city

    def clean_area(self):
        area = self.cleaned_data.get('area')
        if area:
            area = area.strip()
            if len(area) > 100:
                raise forms.ValidationError(_("Area name cannot exceed 100 characters."))
        return area

    def clean_bio(self):
        bio = self.cleaned_data.get('bio')
        if bio:
            bio = bio.strip()
            if len(bio) > 500:
                raise forms.ValidationError(_("Bio cannot exceed 500 characters."))
        return bio


class TuitionJobPostForm(forms.ModelForm):
    """Validates Guardian tuition job postings."""

    # Free-text location becomes optional when the structured cascade is used;
    # clean() derives it from the cascade when left blank.
    location = forms.CharField(required=False, max_length=255)

    class Meta:
        model = TuitionJobPost
        fields = [
            'subject',
            'student_class',
            'medium',
            'institute',
            'wanted_teacher_gender',
            'student_count_and_gender',
            'days_per_week',
            'time_slot',
            'salary_offer',
            'joining_date',
            'location',
            'location_details',
            'division',
            'district',
            'upazila',
            'ward_union',
            'area',
        ]

    def clean(self):
        cleaned = super().clean()
        _clean_geo(cleaned)
        if not (cleaned.get('location') or '').strip():
            derived = bd_locations.display_location(
                cleaned.get('division', ''),
                cleaned.get('district', ''),
                cleaned.get('upazila', ''),
                cleaned.get('ward_union', ''),
                cleaned.get('area', ''),
            )
            if derived:
                cleaned['location'] = derived
            else:
                raise forms.ValidationError(_('Please select a location from the cascade or type an area/city.'))
        return cleaned

    def clean_days_per_week(self):
        days = self.cleaned_data.get('days_per_week')
        if days is None or days < 1 or days > 7:
            raise forms.ValidationError(_("Days per week must be between 1 and 7."))
        return days

    def clean_salary_offer(self):
        salary = self.cleaned_data.get('salary_offer')
        if salary is None or salary < 0:
            raise forms.ValidationError(_("Salary offer must be 0 or greater."))
        return salary

    def clean_joining_date(self):
        joining_date = self.cleaned_data.get('joining_date')
        if joining_date:
            joining_date = joining_date.strip()
            if len(joining_date) > 100:
                raise forms.ValidationError(_("Joining date cannot exceed 100 characters."))
        return joining_date


class ReviewForm(forms.ModelForm):
    """Validates a Guardian's post-hire rating and review comment."""

    class Meta:
        model = Review
        fields = ['rating', 'comment']

    def clean_rating(self):
        rating = self.cleaned_data.get('rating')
        if rating is None or rating < 1 or rating > 5:
            raise forms.ValidationError(_("Rating must be between 1 and 5 stars."))
        return rating


# ── Admin panel forms ────────────────────────────────────────────────────────

class AdminLoginForm(forms.Form):
    email = forms.EmailField(label=_("Email"))
    password = forms.CharField(label=_("Password"), widget=forms.PasswordInput)


class AddAdminForm(forms.Form):
    email = forms.EmailField(label=_("Admin email"))
    display_name = forms.CharField(label=_("Display name (optional)"), required=False, max_length=150)

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if AdminProfile.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(_("This email already belongs to an admin account."))
        return email


class BanForm(forms.Form):
    DURATION_CHOICES = [
        ('PERMANENT', _("Permanent")),
        ('7', _("7 days")),
        ('30', _("30 days")),
        ('90', _("90 days")),
        ('CUSTOM', _("Custom days")),
    ]
    reason = forms.CharField(label=_("Ban reason"), max_length=255)
    duration = forms.ChoiceField(label=_("Ban duration"), choices=DURATION_CHOICES, initial='PERMANENT')
    custom_days = forms.IntegerField(label=_("Custom days"), required=False, min_value=1, max_value=3650)

    def clean(self):
        cleaned = super().clean()
        if cleaned.get('duration') == 'CUSTOM' and not cleaned.get('custom_days'):
            raise forms.ValidationError(_("Please enter the number of days for a custom ban."))
        return cleaned


class _MultiFileInput(forms.FileInput):
    """FileInput that permits selecting several evidence images at once."""

    allow_multiple_selected = True


class _MultiFileField(forms.FileField):
    """FileField companion to _MultiFileInput: cleans a list of uploads."""

    widget = _MultiFileInput

    def to_python(self, data):
        if data in self.empty_values or data == []:
            return []
        if isinstance(data, (list, tuple)):
            return [super().to_python(item) for item in data if item not in self.empty_values]
        return [super().to_python(data)]

    def clean(self, data, initial=None):
        # Validate each file with FileField checks without re-entering this
        # field's list-aware to_python (which would nest files in lists).
        files = data if isinstance(data, (list, tuple)) else ([data] if data else [])
        cleaned = []
        for uploaded in files:
            if uploaded in self.empty_values:
                continue
            value = forms.FileField.to_python(self, uploaded)
            if value is None:
                continue
            self.validate(value)
            self.run_validators(value)
            cleaned.append(value)
        if self.required and not cleaned:
            raise forms.ValidationError(self.error_messages['required'], code='required')
        return cleaned


class ReportForm(forms.Form):
    category = forms.ChoiceField(label=_("Category"), choices=SupportTicket.CATEGORY_CHOICES)
    description = forms.CharField(
        label=_("Description"), max_length=2000,
        widget=forms.Textarea(attrs={'rows': 5}),
    )
    images = _MultiFileField(
        label=_("Evidence images (optional)"), required=False,
        widget=_MultiFileInput(attrs={'multiple': True, 'accept': 'image/*'}),
    )

    def clean_description(self):
        description = (self.cleaned_data.get('description') or '').strip()
        if len(description) < 10:
            raise forms.ValidationError(_("Please describe the problem in a little more detail."))
        return description

    def clean_images(self):
        uploaded = self.cleaned_data.get('images') or []
        if isinstance(uploaded, (list, tuple)):
            return validate_ticket_images(list(uploaded))
        return validate_ticket_images([uploaded])


def validate_ticket_images(files):
    """Validate a list of uploaded evidence images (type + size + count)."""
    cleaned = []
    for uploaded in (files or []):
        if not uploaded:
            continue
        content_type = getattr(uploaded, 'content_type', '') or ''
        if not content_type.startswith('image/'):
            raise forms.ValidationError(_("Evidence files must be images."))
        if uploaded.size > 5 * 1024 * 1024:
            raise forms.ValidationError(_("Each evidence image must be at most 5 MB."))
        cleaned.append(uploaded)
    if len(cleaned) > 5:
        raise forms.ValidationError(_("You can attach at most 5 evidence images."))
    return cleaned


class TicketReplyForm(forms.Form):
    body = forms.CharField(
        label=_("Message"), max_length=2000,
        widget=forms.Textarea(attrs={'rows': 4}),
    )
    is_internal = forms.BooleanField(
        label=_("Internal note (only admins can see this)"), required=False,
    )
    images = _MultiFileField(
        label=_("More evidence images (optional)"), required=False,
        widget=_MultiFileInput(attrs={'multiple': True, 'accept': 'image/*'}),
    )

    def clean_images(self):
        uploaded = self.cleaned_data.get('images') or []
        if isinstance(uploaded, (list, tuple)):
            return validate_ticket_images(list(uploaded))
        return validate_ticket_images([uploaded])


class AdminTutorEditForm(forms.ModelForm):
    """Admin-side correction of a tutor profile (ban fields stay out of this form)."""

    class Meta:
        model = TutorProfile
        fields = [
            'gender', 'phone_number', 'email_contact', 'city', 'current_area',
            'preferred_area', 'division', 'district', 'upazila', 'ward_union',
            'institution', 'expertise', 'expected_salary', 'is_verified',
            'education_background', 'medium', 'academic_year',
        ]


class AdminGuardianEditForm(forms.ModelForm):
    """Admin-side correction of a guardian profile (ban fields stay out of this form)."""

    class Meta:
        model = GuardianProfile
        fields = [
            'phone_number', 'city', 'area', 'division', 'district', 'upazila',
            'ward_union', 'bio', 'is_verified',
        ]


class AdminJobPostForm(TuitionJobPostForm):
    """Job-post form used by admins to post on behalf of a guardian."""

    guardian = forms.ModelChoiceField(
        label=_("Guardian"),
        queryset=Profile.objects.filter(role='GUARDIAN').select_related('user').order_by('user__username'),
    )

    class Meta(TuitionJobPostForm.Meta):
        fields = TuitionJobPostForm.Meta.fields + ['guardian']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['guardian'].label_from_instance = lambda obj: obj.user.username