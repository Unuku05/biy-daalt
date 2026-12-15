from django import template

register = template.Library()


def _rating_data(value):
    if value is None:
        return {'stars': ['empty'] * 5, 'rating_value': None, 'rating_text': 'No ratings yet'}
    numeric = float(value)
    stars = []
    for position in range(1, 6):
        if numeric >= position:
            stars.append('full')
        elif numeric >= position - 0.5:
            stars.append('half')
        else:
            stars.append('empty')
    return {'stars': stars, 'rating_value': numeric, 'rating_text': f'{numeric:.1f}/5'}


@register.inclusion_tag('includes/rating_stars.html')
def rating_stars(value):
    return _rating_data(value)


@register.inclusion_tag('includes/product_rating.html')
def product_rating(value, count=0):
    data = _rating_data(value)
    data['review_count'] = count or 0
    return data
