from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from .models import MenuItem, Order, Restaurant



# Reusable Tailwind class for form inputs
INPUT_CLASS = "w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-red-500 focus:border-red-500"

# ------------------------------------
# Restaurant Registration Form
# ------------------------------------
class RestaurantRegisterForm(UserCreationForm):
    # Overriding UserCreationForm fields to add standard HTML widgets
    username = forms.CharField(
        label="Username",
        max_length=150,
        widget=forms.TextInput(attrs={'placeholder': 'unique_username'})
    )
    email = forms.EmailField(
        label="Email Address",
        max_length=254,
        required=True,
        widget=forms.EmailInput(attrs={'placeholder': 'contact@restaurant.com'})
    )
    
    # Restaurant Profile fields (no class needed here, widget_tweaks handles it)
    name = forms.CharField(
        label="Restaurant Name",
        max_length=100,
        widget=forms.TextInput(attrs={'placeholder': 'e.g., The Grill House'})
    )
    
    address = forms.CharField(
        label="Business Address",
        max_length=255,
        widget=forms.TextInput(attrs={'placeholder': '123 Main Street'})
    )
    
    phone = forms.CharField(
        label="Contact Phone",
        max_length=15,
        widget=forms.TextInput(attrs={'placeholder': '555-123-4567'})
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('username', 'email') 

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        
        if commit:
            user.save()
            
            # Create the associated Restaurant profile
            restaurant = Restaurant.objects.create(
                user=user,
                name=self.cleaned_data['name'],
                address=self.cleaned_data['address'],
                phone=self.cleaned_data['phone']
            )
            return restaurant
        
        return user
    

# Form for users to select quantity when adding to cart
class AddToCartForm(forms.Form):
    quantity = forms.IntegerField(
        min_value=1,
        initial=1,
        widget=forms.NumberInput(attrs={'class': INPUT_CLASS + ' text-center', 'min': 1})
    )
    menu_item_id = forms.IntegerField(widget=forms.HiddenInput())

# Form for the final checkout (excluding payment processing which is usually external)
class CheckoutForm(forms.Form):
    address = forms.CharField(
        max_length=255,
        widget=forms.TextInput(attrs={'class': INPUT_CLASS, 'placeholder': 'Delivery Address'})
    )
    phone = forms.CharField(
        max_length=15,
        widget=forms.TextInput(attrs={'class': INPUT_CLASS, 'placeholder': 'Contact Phone Number'})
    )

    payment_method = forms.ChoiceField(
        choices=[('card', 'Credit/Debit Card'), ('cod', 'Cash on Delivery')],
        widget=forms.RadioSelect(
            attrs={
                'class': 'mt-2 space-y-2',
            }))

class MenuItemForm(forms.ModelForm):
    class Meta:
        model = MenuItem
        fields = ['name', 'description', 'price', 'is_available', 'image']
        widgets = {
            'name': forms.TextInput(attrs={'class': INPUT_CLASS}),
            'description': forms.Textarea(attrs={'class': INPUT_CLASS, 'rows': 3}),
            'price': forms.NumberInput(attrs={'class': INPUT_CLASS}),
            'is_available': forms.CheckboxInput(attrs={'class': 'w-4 h-4 text-red-600 border-gray-300 rounded focus:ring-red-500'}),
            'image': forms.FileInput(attrs={'class': 'w-full text-sm text-gray-500 file:mr-4 file:py-2 file:px-4 file:rounded-full file:border-0 file:text-sm file:font-semibold file:bg-red-50 file:text-red-700 hover:file:bg-red-100'}),
        }