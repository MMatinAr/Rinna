from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver


def _file_name(value):
    return value.name if value else ""


def register_image_cleanup(model, field_names):
    """Delete old image files when they are replaced or their row is removed."""
    field_names = tuple(field_names)

    def storage(field_name):
        return model._meta.get_field(field_name).storage

    @receiver(pre_save, sender=model, weak=False)
    def capture_previous(sender, instance, raw=False, **kwargs):
        if raw or not instance.pk:
            instance._previous_image_names = {}
            return
        previous = sender.objects.filter(pk=instance.pk).first()
        instance._previous_image_names = {
            name: _file_name(getattr(previous, name, "")) if previous else ""
            for name in field_names
        }

    @receiver(post_save, sender=model, weak=False)
    def delete_replaced(sender, instance, raw=False, **kwargs):
        if raw:
            return
        previous = getattr(instance, "_previous_image_names", None) or {}
        for name in field_names:
            old_name = previous.get(name, "")
            new_name = _file_name(getattr(instance, name, ""))
            if old_name and old_name != new_name:
                storage(name).delete(old_name)
        instance._previous_image_names = {}

    @receiver(post_delete, sender=model, weak=False)
    def delete_on_remove(sender, instance, **kwargs):
        for name in field_names:
            old_name = _file_name(getattr(instance, name, ""))
            if old_name:
                storage(name).delete(old_name)
