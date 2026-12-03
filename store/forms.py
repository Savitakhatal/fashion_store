import re
from django import forms
from django.contrib.auth.models import User
from .models import Address, ContactMessage, Profile, Review


class AccountUserForm(forms.ModelForm):
    email = forms.EmailField(required=True)

    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'email']
        widgets = {
            'first_name': forms.TextInput(attrs={'autocomplete': 'given-name'}),
            'last_name': forms.TextInput(attrs={'autocomplete': 'family-name'}),
            'email': forms.EmailInput(attrs={'autocomplete': 'email'}),
        }

    def clean_email(self):
        email = self.cleaned_data['email'].strip()
        if User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError('An account with this email address already exists.')
        return email


class ProfileForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ['phone', 'photo']
        widgets = {
            'phone': forms.TelInput(attrs={'autocomplete': 'tel', 'maxlength': 20}),
            'photo': forms.ClearableFileInput(attrs={
                'accept': '.jpg,.jpeg,.png,.gif,.webp',
                'data-photo-input': 'true',
            }),
        }

    def clean_photo(self):
        photo = self.cleaned_data.get('photo')
        if photo and photo.size > 5 * 1024 * 1024:
            raise forms.ValidationError('Choose an image smaller than 5 MB.')
        return photo

class AddressForm(forms.ModelForm):
    class Meta:
        model = Address
        fields = ['full_name', 'address_line1', 'address_line2', 'city', 'state', 'zip_code', 'phone']

    def clean_full_name(self):
        value = self.cleaned_data.get('full_name', '').strip()
        if len(value) < 2:
            raise forms.ValidationError('Please enter your full name.')
        return value

    def clean_zip_code(self):
        value = self.cleaned_data.get('zip_code', '').strip()
        if not re.fullmatch(r'[A-Za-z0-9\s\-]{4,12}', value):
            raise forms.ValidationError('Please enter a valid postal code.')
        return value

    def clean_phone(self):
        value = self.cleaned_data.get('phone', '').strip()
        digits = re.sub(r'\D', '', value)
        if not re.fullmatch(r'\+?[\d\s\-()]{7,15}', value) or not 10 <= len(digits) <= 15:
            raise forms.ValidationError('Please enter a valid 10 to 15 digit phone number.')
        return value


class ReviewForm(forms.ModelForm):
    rating = forms.IntegerField(min_value=1, max_value=5)

    class Meta:
        model = Review
        fields = ['rating', 'comment']
        widgets = {
            'comment': forms.Textarea(attrs={
                'rows': 3,
                'placeholder': 'Share your thoughts on fit, fabric, and styling...',
            }),
        }

    def clean_comment(self):
        comment = self.cleaned_data.get('comment', '').strip()
        if len(comment) < 5:
            raise forms.ValidationError('Please write at least 5 characters for your review.')
        return comment


class NewsletterSignupForm(forms.Form):
    email = forms.EmailField(max_length=254)
    consent = forms.BooleanField(required=True)

    def clean_email(self):
        return self.cleaned_data['email'].strip().lower()


class ContactForm(forms.ModelForm):
    subject = forms.ChoiceField(
        choices=(('', 'Select a subject'),) + ContactMessage.SUBJECT_CHOICES,
        required=True,
        error_messages={'required': 'Please select a subject for your inquiry.'},
    )

    class Meta:
        model = ContactMessage
        fields = ['full_name', 'email', 'phone', 'subject', 'order_id', 'message']
        widgets = {
            'full_name': forms.TextInput(attrs={
                'placeholder': 'Enter your full name',
                'autocomplete': 'name',
                'maxlength': 120,
            }),
            'email': forms.EmailInput(attrs={
                'placeholder': 'you@example.com',
                'autocomplete': 'email',
                'maxlength': 254,
            }),
            'phone': forms.TextInput(attrs={
                'type': 'tel',
                'placeholder': '+91 98765 43210',
                'autocomplete': 'tel',
                'maxlength': 20,
            }),
            'order_id': forms.TextInput(attrs={
                'placeholder': 'Optional (e.g. #1024)',
                'maxlength': 40,
            }),
            'message': forms.Textarea(attrs={
                'placeholder': 'Tell us how we can assist you...',
                'rows': 5,
            }),
        }
        error_messages = {
            'full_name': {'required': 'Please enter your full name.'},
            'email': {
                'required': 'Please enter your email address.',
                'invalid': 'Please enter a valid email address.',
            },
            'phone': {'required': 'Please enter your phone number.'},
            'message': {'required': 'Please enter your message.'},
        }

    def clean_full_name(self):
        full_name = self.cleaned_data.get('full_name', '').strip()
        if len(full_name) < 2:
            raise forms.ValidationError('Please enter at least 2 characters for your name.')
        return full_name

    def clean_email(self):
        return self.cleaned_data.get('email', '').strip().lower()

    def clean_phone(self):
        phone = self.cleaned_data.get('phone', '').strip()
        if not re.fullmatch(r'\+?[\d\s\-()]{7,20}', phone):
            raise forms.ValidationError('Please enter a valid phone number (10 to 15 digits).')
        digits = re.sub(r'\D', '', phone)
        if not 10 <= len(digits) <= 15:
            raise forms.ValidationError('Please enter a valid phone number (10 to 15 digits).')
        return phone

    def clean_order_id(self):
        return self.cleaned_data.get('order_id', '').strip()

    def clean_message(self):
        message = self.cleaned_data.get('message', '').strip()
        if len(message) < 10:
            raise forms.ValidationError('Please enter a message of at least 10 characters.')
        return message
