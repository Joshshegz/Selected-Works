from django.contrib.auth import login
from django import forms
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.views import LogoutView, RedirectURLMixin
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.views.generic import FormView


class AccountEmailForm(forms.Form):
    email = forms.EmailField(required=False, max_length=254)


@login_required
def account_settings(request):
    form = AccountEmailForm(
        request.POST if request.method == "POST" else None, initial={"email": request.user.email},
    )
    if request.method == "POST" and form.is_valid():
        request.user.email = form.cleaned_data["email"]
        request.user.save(update_fields=["email"])
        return redirect("account_settings")
    return render(request, "registration/settings.html", {"form": form})


class SignupView(RedirectURLMixin, FormView):
    template_name = "registration/signup.html"
    form_class = UserCreationForm
    next_page = reverse_lazy("experience:entry_list")

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields["username"].help_text = ""
        form.fields["password1"].help_text = "Use at least 8 characters."
        form.fields["password2"].help_text = ""
        form.fields["password2"].label = "Confirm password"
        return form

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect(self.get_success_url())
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        return super().get_context_data(next=self.get_redirect_url(), **kwargs)

    def form_valid(self, form):
        login(self.request, form.save())
        return super().form_valid(form)


class SignoutView(LogoutView):
    http_method_names = ["get", "post", "head", "options"]
    next_page = reverse_lazy("home")

    def get(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect("home")
        return render(request, "registration/logout.html")
