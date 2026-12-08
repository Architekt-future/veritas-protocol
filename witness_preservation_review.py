"""Keep a model's review separate from a detector's fired signal and verdict."""

_STATUSES = {
    'supported': ('підтверджено', 'supported'),
    'unsupported': ('не підтверджено', 'unsupported'),
    'uncertain': ('невизначено', 'uncertain'),
}


def apply_preservation_review(text, review, *, is_en=False):
    """Preserve the verdict and body; append the review or an explicit gap.

    Validating the shape does not validate the model's substantive judgment.
    """
    if isinstance(review, dict):
        status, reason = review.get('status'), review.get('reason')
        if isinstance(status, str) and status in _STATUSES and isinstance(reason, str):
            reason = ' '.join(reason.split())
            if 12 <= len(reason) <= 360 and '<' not in reason and '>' not in reason:
                label = _STATUSES[status][is_en]
                header = 'Witness review of the protection signal' if is_en else 'Оцінка сигналу захисту Свідком'
                return f'{text}\n\n{header} ({label}): {reason}', {'status': status, 'reason': reason}
    warning = (
        'The protection detector fired, but the Witness did not provide a separate assessment.'
        if is_en else 'Модуль захисту спрацював, але Свідок не надав окремого пояснення.'
    )
    return f'{text}\n\n{warning}', {'status': 'unaddressed'}
