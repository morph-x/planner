"""کلاس پایه همه تب‌ها. برای تب جدید از این ارث ببر و NAME و build و refresh را بنویس."""


class BaseTab:
    NAME = ""   # اسم تب (همان چیزی که بالای پنجره دیده می‌شود)

    def __init__(self, app, tab):
        self.app = app
        self.build(tab)

    def build(self, tab):
        """ساخت ویجت‌ها (یک بار)."""
        raise NotImplementedError

    def refresh(self):
        """به‌روزرسانی محتوا از دیتابیس (با هر تغییر صدا زده می‌شود)."""

    def on_theme_change(self):
        """بعد از تعویض تم روشن/تیره."""

    def on_close(self):
        """موقع بستن برنامه."""
