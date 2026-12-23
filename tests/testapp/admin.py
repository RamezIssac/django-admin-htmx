from django import forms
from django.contrib import admin
from django.contrib.admin.helpers import ACTION_CHECKBOX_NAME
from django.contrib.auth import admin as auth_admin
from django.contrib.auth.models import Group, User
from django.forms.models import BaseInlineFormSet
from django.http import HttpResponse, HttpResponseRedirect
from django.shortcuts import render
from django.urls import path

from admin_htmx import HtmxAdminMixin

from .models import Client, Delivery, Sales, SalesItem, Tag

site = admin.AdminSite()


class SalesForm(forms.ModelForm):
    """The sales form; its ``clean()`` raises a non-field error."""

    def clean(self):
        """Slugs start with S-."""
        cleaned = super().clean()
        if cleaned.get("slug") and not cleaned["slug"].startswith("S-"):
            raise forms.ValidationError("Slug must start with S-.")
        return cleaned


class ClientForm(forms.ModelForm):
    """The client form; ``clean_notes()`` raises a field error inside the collapsed fieldset."""

    def clean_notes(self):
        """Notes say something other than "bad"."""
        if self.cleaned_data["notes"] == "bad":
            raise forms.ValidationError("Notes cannot be bad.")
        return self.cleaned_data["notes"]


class SalesItemForm(forms.ModelForm):
    """An item row; its ``clean()`` raises a row-level non-field error."""

    def clean(self):
        """A free product has no price."""
        cleaned = super().clean()
        if cleaned.get("product") == "free" and cleaned.get("price"):
            raise forms.ValidationError("A free product has no price.")
        return cleaned


class SalesItemFormSet(BaseInlineFormSet):
    """The items formset; its ``clean()`` raises a formset-level error."""

    def clean(self):
        """Each product appears once."""
        super().clean()
        products = [f.cleaned_data["product"] for f in self.forms if f.cleaned_data.get("product")]
        if len(products) != len(set(products)):
            raise forms.ValidationError("Each product appears once.")


class SalesItemInline(admin.TabularInline):
    """Sales items, edited on the sales change form."""

    model = SalesItem
    form = SalesItemForm
    formset = SalesItemFormSet
    extra = 0


@admin.register(Client, site=site)
class ClientAdmin(HtmxAdminMixin, admin.ModelAdmin):
    """Clients; a client with sales is protected from deletion. The notes sit in a collapsed fieldset."""

    form = ClientForm
    fieldsets = [(None, {"fields": ["name"]}), ("More", {"classes": ["collapse"], "fields": ["notes"]})]
    list_display = ["name", "notes"]
    search_fields = ["name"]
    save_as = True


@admin.register(Tag, site=site)
class TagAdmin(admin.ModelAdmin):
    """Tags: an admin without the mixin."""


@admin.register(Sales, site=site)
class SalesAdmin(HtmxAdminMixin, admin.ModelAdmin):
    """Sales: filters, date hierarchy, search, actions, an inline and a file field."""

    form = SalesForm
    inlines = [SalesItemInline]
    list_display = ["slug", "date", "client", "status", "value", "band", "posted"]
    list_filter = ["status", "client", "tags"]
    date_hierarchy = "date"
    search_fields = ["slug", "client__name"]
    ordering = ["-pk"]  # the changelist's own default, which the autocomplete of deliveries needs spelled out
    readonly_fields = ["band", "item_total"]
    actions = ["mark_posted", "export_csv", "confirm_page", "fail"]
    htmx_native_actions = ["export_csv"]
    save_as = True

    def get_urls(self):
        """The stock URLs, ``export/`` (a CSV file), ``remind/`` (a message, no page) and ``latest/`` (a redirect)."""
        view = self.admin_site.admin_view
        export = view(lambda request: self.export_csv(request, self.get_queryset(request)))
        return [
            path("export/", export),
            path("remind/", view(self.remind)),
            path("latest/", view(self.latest)),
            *super().get_urls(),
        ]

    def remind(self, request):
        """Adds a message and shows no page: the message waits for the next page."""
        self.message_user(request, "Reminder.")
        return HttpResponse(status=204)

    def latest(self, request):
        """Redirects to the changelist ordered by date, without a message."""
        return self.htmx_respond(request, HttpResponseRedirect("/admin/testapp/sales/?o=-2"))

    @admin.display(description="Band")
    def band(self, obj):
        """High or low, from the value."""
        return "high" if obj.value >= 1000 else "low"

    @admin.display(boolean=True, description="Posted")
    def posted(self, obj):
        """Whether the sales document is posted."""
        return obj.status == "posted"

    @admin.display(description="Item total")
    def item_total(self, obj):
        """Sum of quantity times price over the saved items."""
        return sum(item.quantity * item.price for item in obj.items.all()) if obj.pk else 0

    @admin.action(description="Mark selected sales as posted")
    def mark_posted(self, request, queryset):
        """Returns None: the changelist redirects to itself with a message."""
        self.message_user(request, f"{queryset.update(status='posted')} posted.")

    @admin.action(description="Export selected sales as CSV")
    def export_csv(self, request, queryset):
        """Returns a file."""
        rows = "".join(f"{s.slug},{s.date},{s.value}\n" for s in queryset.order_by("pk"))
        response = HttpResponse("slug,date,value\n" + rows, content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="sales.csv"'
        return response

    @admin.action(description="Set back to draft, after a confirmation page")
    def confirm_page(self, request, queryset):
        """Returns a rendered HttpResponse whose form posts back to run the action."""
        if request.POST.get("confirmed"):
            self.message_user(request, f"{queryset.update(status='draft')} set back to draft.")
            return None
        context = {**self.admin_site.each_context(request), "queryset": queryset, "checkbox": ACTION_CHECKBOX_NAME}
        return render(request, "testapp/confirm_page.html", context)

    @admin.action(description="Raise an error")
    def fail(self, request, queryset):
        """Raises: the server answers with its 500 page."""
        raise RuntimeError("the fail action always raises")


@admin.register(Delivery, site=site)
class DeliveryAdmin(HtmxAdminMixin, admin.ModelAdmin):
    """Deliveries, edited in the changelist with a date and an autocomplete field."""

    list_display = ["__str__", "sales", "due", "delivered"]
    list_editable = ["sales", "due", "delivered"]
    autocomplete_fields = ["sales"]
    list_per_page = 20


@admin.register(User, site=site)
class UserAdmin(HtmxAdminMixin, auth_admin.UserAdmin):
    """The auth user admin: groups and permissions use ``filter_horizontal``."""


@admin.register(Group, site=site)
class GroupAdmin(HtmxAdminMixin, auth_admin.GroupAdmin):
    """The auth group admin, with htmx switched off."""

    htmx_enabled = False


live_site = admin.AdminSite(name="live")
# the same admins under /live/, with live validation switched on
for model, model_admin in site._registry.items():
    live = type(f"Live{type(model_admin).__name__}", (type(model_admin),), {"htmx_live_validation": True})
    live_site.register(model, live)
