from django import forms
from .models import Application, TuitionJobPost, TutorProfile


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
            'avatar_url',
            'cv_url',
            'institution',
            'academic_year',
            'expertise',
            'education_background',
            'masters_dept',
            'masters_univ',
            'honours_dept',
            'honours_univ',
            'hsc_group',
            'hsc_result',
            'hsc_college',
            'ssc_group',
            'ssc_result',
            'ssc_school',
            'medium',
        ]

    def clean_expected_salary(self):
        salary = self.cleaned_data.get('expected_salary')
        if salary is None:
            return 0
        if salary < 0:
            raise forms.ValidationError("Expected salary cannot be negative.")
        return salary


class TuitionJobPostForm(forms.ModelForm):
    """Validates Guardian tuition job postings."""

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
        ]

    def clean_days_per_week(self):
        days = self.cleaned_data.get('days_per_week')
        if days is None or days < 1 or days > 7:
            raise forms.ValidationError("Days per week must be between 1 and 7.")
        return days

    def clean_salary_offer(self):
        salary = self.cleaned_data.get('salary_offer')
        if salary is None or salary < 0:
            raise forms.ValidationError("Salary offer must be 0 or greater.")
        return salary


class SchedulingProposalForm(forms.ModelForm):
    """Validates Guardian interview time slots and/or direct phone contact."""

    class Meta:
        model = Application
        fields = [
            'proposed_time_1',
            'proposed_time_2',
            'proposed_time_3',
            'guardian_phone_provided',
        ]

    def clean(self):
        cleaned = super().clean()
        for key in self.Meta.fields:
            if key in cleaned and isinstance(cleaned[key], str):
                cleaned[key] = cleaned[key].strip()

        if not cleaned.get('proposed_time_1') and not cleaned.get('guardian_phone_provided'):
            raise forms.ValidationError(
                "Please provide at least one interview time slot or a contact phone number."
            )
        return cleaned
