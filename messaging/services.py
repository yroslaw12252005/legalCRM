from .models import Conversation


def ordered_users(first, second):
    return (first, second) if first.pk < second.pk else (second, first)


def get_or_create_conversation(user, other):
    user_a, user_b = ordered_users(user, other)
    conversation, _ = Conversation.objects.get_or_create(
        company_id=user.companys_id,
        user_a=user_a,
        user_b=user_b,
    )
    return conversation


def user_can_access_conversation(user, conversation):
    return (
        conversation.company_id == user.companys_id
        and user.id in {conversation.user_a_id, conversation.user_b_id}
    )
