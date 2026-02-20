from django.shortcuts import redirect, get_object_or_404
from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib import messages
from django.db.models import Avg, Q
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import (
    ListView, DetailView, CreateView, UpdateView, DeleteView, FormView, TemplateView
)
from django.http import HttpResponseForbidden

from .models import Movie, Genre, Tag, Comment
from .forms import RegisterForm, MovieForm, CommentForm, SearchForm


class RegisterView(FormView):
    template_name = 'register.html'
    form_class = RegisterForm
    success_url = reverse_lazy('movie_list')

    def form_valid(self, form):
        user = form.save()
        login(self.request, user)
        messages.success(self.request, f'Добро пожаловать, {user.username}! 🎬')
        return super().form_valid(form)

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect('movie_list')
        return super().dispatch(request, *args, **kwargs)


class LoginView(FormView):
    template_name = 'login.html'
    form_class = AuthenticationForm
    success_url = reverse_lazy('movie_list')

    def form_valid(self, form):
        user = form.get_user()
        login(self.request, user)
        messages.success(self.request, f'Привет, {user.username}! 👋')
        return super().form_valid(form)

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect('movie_list')
        return super().dispatch(request, *args, **kwargs)


class LogoutView(View):
    def get(self, request):
        logout(request)
        messages.info(request, 'Вы вышли из системы.')
        return redirect('login')



class MovieListView(ListView):
    model = Movie
    template_name = 'movie_list.html'
    context_object_name = 'movies'
    paginate_by = 9

    def get_queryset(self):
        qs = Movie.objects.select_related('genre', 'created_by').prefetch_related('tags', 'ratings')


        query = self.request.GET.get('q', '').strip()
        if query:
            qs = qs.filter(title__icontains=query)


        genre_slug = self.request.GET.get('genre', '').strip()
        if genre_slug:
            qs = qs.filter(genre__slug=genre_slug)

        qs = qs.annotate(avg_rating=Avg('ratings__score')).order_by('-avg_rating', '-created_at')

        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['genres'] = Genre.objects.all()
        ctx['search_form'] = SearchForm(self.request.GET)
        ctx['current_genre'] = self.request.GET.get('genre', '')
        ctx['search_query'] = self.request.GET.get('q', '')
        return ctx


class MovieDetailView(DetailView):
    model = Movie
    template_name = 'movie_detail.html'
    context_object_name = 'movie'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['comment_form'] = CommentForm()
        ctx['comments'] = self.object.comments.select_related('author').order_by('-created_at')
        ctx['avg_rating'] = self.object.average_rating()
        return ctx


class MovieCreateView(LoginRequiredMixin, CreateView):
    model = Movie
    form_class = MovieForm
    template_name = 'movie_form.html'
    success_url = reverse_lazy('movie_list')

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        messages.success(self.request, f'Фильм «{form.instance.title}» успешно добавлен! 🎬')
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['action'] = 'Добавить фильм'
        return ctx


class MovieUpdateView(LoginRequiredMixin, UpdateView):
    model = Movie
    form_class = MovieForm
    template_name = 'movie_form.html'

    def dispatch(self, request, *args, **kwargs):
        obj = self.get_object()
        if not request.user.is_superuser and obj.created_by != request.user:
            return HttpResponseForbidden('Вы не можете редактировать этот фильм.')
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        messages.success(self.request, f'Фильм «{form.instance.title}» обновлён! ✏️')
        return super().form_valid(form)

    def get_success_url(self):
        return reverse_lazy('movie_detail', kwargs={'pk': self.object.pk})

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['action'] = 'Редактировать фильм'
        return ctx


class MovieDeleteView(LoginRequiredMixin, DeleteView):
    model = Movie
    template_name = 'movie_confirm_delete.html'
    success_url = reverse_lazy('movie_list')

    def dispatch(self, request, *args, **kwargs):
        obj = self.get_object()
        if not request.user.is_superuser and obj.created_by != request.user:
            return HttpResponseForbidden('Вы не можете удалить этот фильм.')
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        messages.success(self.request, 'Фильм удалён.')
        return super().form_valid(form)



class CommentCreateView(LoginRequiredMixin, View):

    def post(self, request, pk):
        movie = get_object_or_404(Movie, pk=pk)
        form = CommentForm(request.POST)
        if form.is_valid():
            comment = form.save(commit=False)
            comment.movie = movie
            comment.author = request.user
            comment.save()
            messages.success(request, 'Комментарий добавлен! 💬')
        else:
            messages.error(request, 'Ошибка при добавлении комментария.')
        return redirect('movie_detail', pk=pk)


class CommentDeleteView(LoginRequiredMixin, View):

    def post(self, request, pk):
        comment = get_object_or_404(Comment, pk=pk)
        if comment.author != request.user and not request.user.is_superuser:
            return HttpResponseForbidden()
        movie_pk = comment.movie.pk
        comment.delete()
        messages.success(request, 'Комментарий удалён.')
        return redirect('movie_detail', pk=movie_pk)
