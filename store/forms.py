from django import forms
from django.core.exceptions import ValidationError

from .models import ReviewRating


class ReviewRatingForm(forms.ModelForm):
    rating = forms.ChoiceField(
        choices=[(str(value), f'{value} star' if value == 1 else f'{value} stars') for value in range(1, 6)],
        widget=forms.RadioSelect(attrs={'class': 'review-rating-input'}),
        label='Your rating',
    )

    class Meta:
        model = ReviewRating
        fields = ('rating', 'title', 'review')
        widgets = {
            'title': forms.TextInput(attrs={
                'class': 'form-control', 'maxlength': 100, 'autocomplete': 'off',
                'placeholder': 'Summarize your experience',
            }),
            'review': forms.Textarea(attrs={
                'class': 'form-control', 'rows': 5, 'maxlength': 500,
                'placeholder': 'What should other shoppers know?',
            }),
        }

    def clean_rating(self):
        rating = float(self.cleaned_data['rating'])
        if rating not in (1, 2, 3, 4, 5):
            raise ValidationError('Choose a rating from 1 to 5 stars.')
        return rating

    def clean_title(self):
        title = self.cleaned_data['title'].strip()
        if not title:
            raise ValidationError('Enter a review title.')
        return title

    def clean_review(self):
        review = self.cleaned_data['review'].strip()
        if not review:
            raise ValidationError('Enter your review.')
        if len(review) > 500:
            raise ValidationError('Reviews must be 500 characters or fewer.')
        return review
