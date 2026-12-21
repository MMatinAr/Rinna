from django.db import transaction
from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver


def _file_name(value):
    return value.name if value else ""


def register_image_cleanup(model, field_names):
    """Delete old image files on commit when they are replaced or removed.

    Deletion is deferred with ``transaction.on_commit`` so a rolled-back save
    never removes a file the database still points to. On update only the
    fields actually written (``update_fields`` when given) are inspected, and
    a file still referenced by another row is kept.
    """
    field_names = tuple(field_names)

    def schedule_delete(field_name, old_name):
        if not old_name:
            return
        storage = model._meta.get_field(field_name).storage

        def delete_if_unused():
            still_used = model._default_manager.filter(
                **{field_name: old_name}
            ).exists()
            if not still_used:
                storage.delete(old_name)

        transaction.on_commit(delete_if_unused)

    @receiver(pre_save, sender=model, weak=False)
    def capture_previous(sender, instance, raw=False, update_fields=None, **kwargs):
        instance._previous_image_names = {}
        if raw or not instance.pk:
            return
        if update_fields is None:
            names = field_names
        else:
            update_fields = set(update_fields)
            names = tuple(name for name in field_names if name in update_fields)
        if not names:
            return
        previous = sender._default_manager.filter(pk=instance.pk).first()
        if previous is None:
            return
        instance._previous_image_names = {
            name: _file_name(getattr(previous, name, "")) for name in names
        }

    @receiver(post_save, sender=model, weak=False)
    def delete_replaced(sender, instance, raw=False, **kwargs):
        previous = getattr(instance, "_previous_image_names", None) or {}
        instance._previous_image_names = {}
        if raw:
            return
        for field_name, old_name in previous.items():
            new_name = _file_name(getattr(instance, field_name, ""))
            if old_name and old_name != new_name:
                schedule_delete(field_name, old_name)

    @receiver(post_delete, sender=model, weak=False)
    def delete_on_remove(sender, instance, **kwargs):
        for field_name in field_names:
            schedule_delete(field_name, _file_name(getattr(instance, field_name, "")))
