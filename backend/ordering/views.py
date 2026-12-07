from decimal import Decimal

from django.db import IntegrityError
from django.db.models import Count, Prefetch, Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import get_profile
from accounts.permissions import IsCabasAdmin, IsProvider, IsProviderOrAdmin, IsStudent
from reco.engine import recommend, suggest_basket

from .models import CollectionPoint, DeliveryMode, Order, OrderLine, Rating, WeeklyMenu
from .serializers import (
    AdminSummarySerializer,
    IssueSerializer,
    LineStatusSerializer,
    MarkReadySerializer,
    OrderSerializer,
    OrderWriteSerializer,
    ProductionSerializer,
    ProviderMenuSerializer,
    RatingSerializer,
    ScheduleSerializer,
    WeekSerializer,
)
from .services import (
    admin_summary,
    cancel_order,
    checkout,
    close_due_menus,
    distribution_csv,
    mark_ready,
    month_spent,
    monthly_budget,
    pickup_schedule,
    production_csv,
    production_summary,
    set_line_status,
)

# Ordering is for students only: a caterer or an administrator gets a 403 on these views.
STUDENT_ONLY = [IsAuthenticated, IsStudent]


def orders_queryset():
    return Order.objects.select_related("menu", "menu__provider", "collection_point").prefetch_related(
        "lines", "issues", "menu__collection_points"
    )


class WeekView(APIView):
    """The menu of the week, ranked for the connected student, with a suggested basket."""

    permission_classes = STUDENT_ONLY

    @extend_schema(responses=WeekSerializer, summary="Menu de la semaine recommandé")
    def get(self, request):
        close_due_menus()
        profile = get_profile(request.user)
        menu = WeeklyMenu.current()
        # Budget of the month in which the dishes of this menu are picked up.
        month = (menu.delivery_date if menu else timezone.localdate()).replace(day=1)
        data = {
            "menu": menu,
            "items": [],
            "suggested_basket": [],
            "my_order": None,
            "budget": {
                "weekly_budget": profile.weekly_budget,
                "dishes_per_week": profile.dishes_per_week,
                "meals_per_week": profile.meals_per_week,
                "budget_per_meal": profile.budget_per_meal,
                "monthly_budget": monthly_budget(),
                "month_spent": month_spent(request.user, month),
                "month": month,
            },
            "profile_completed": profile.onboarding_completed,
        }
        if menu is not None:
            recommendations = recommend(menu, request.user, profile=profile)
            fee = Decimal("0")
            if profile.delivery_mode == DeliveryMode.HOME and menu.home_delivery_enabled:
                fee = menu.home_delivery_fee
            basket = suggest_basket(recommendations, profile.dishes_per_week, profile.weekly_budget, fee)
            data["items"] = recommendations
            data["suggested_basket"] = [
                {"menu_item_id": item.id, "quantity": qty, "slot": slot} for item, qty, slot in basket
            ]
            data["my_order"] = (
                orders_queryset().filter(student=request.user, menu=menu, status=Order.Status.CONFIRMED).first()
            )
        return Response(WeekSerializer(data, context={"request": request}).data)


class OrderViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Orders of the connected student. POST places the order of the week and pays it (demo)."""

    serializer_class = OrderSerializer
    permission_classes = STUDENT_ONLY

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # schema generation, no user
            return Order.objects.none()
        return orders_queryset().filter(student=self.request.user)

    def list(self, request, *args, **kwargs):
        close_due_menus()  # so that the tracking shows "confirmed" or "cancelled" right after the deadline
        return super().list(request, *args, **kwargs)

    @extend_schema(
        request=OrderWriteSerializer,
        responses={200: OrderSerializer, 201: OrderSerializer},
        summary="Commander et payer (paiement de démonstration)",
        description=(
            "Enregistre la commande de la semaine et la marque « payée » : c'est un paiement de démonstration, "
            "aucune somme n'est débitée et aucun service de paiement n'est appelé. Le formulaire carte de l'appli "
            "est contrôlé dans le navigateur : n'envoyez jamais de numéro de carte à cette route, elle l'ignore. "
            "La réponse contient le code de retrait. Une commande payée ne se modifie pas : annulez-la "
            "(elle est remboursée) puis passez-en une autre, avant la date limite."
        ),
    )
    def create(self, request):
        payload = OrderWriteSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        data = payload.validated_data
        menu = get_object_or_404(WeeklyMenu, pk=data["menu_id"])
        point = None
        if data.get("collection_point_id"):
            point = CollectionPoint.objects.filter(pk=data["collection_point_id"]).first()
        try:
            order, created = checkout(
                student=request.user,
                menu=menu,
                lines=data["lines"],
                delivery_mode=data["delivery_mode"],
                collection_point=point,
                delivery_address=data.get("delivery_address", ""),
                student_note=data.get("student_note", ""),
            )
        except IntegrityError:
            raise ValidationError("Votre commande est déjà en cours d'enregistrement, réessayez.")
        order = self.get_queryset().get(pk=order.pk)
        return Response(
            OrderSerializer(order, context={"request": request}).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    @extend_schema(
        request=None, responses=OrderSerializer, summary="Annuler la commande (remboursée si elle était payée)"
    )
    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        order = cancel_order(self.get_object())
        return Response(OrderSerializer(self.get_queryset().get(pk=order.pk), context={"request": request}).data)

    @extend_schema(request=IssueSerializer, responses={201: IssueSerializer}, summary="Signaler un problème")
    @action(detail=True, methods=["post"])
    def issues(self, request, pk=None):
        order = self.get_object()
        serializer = IssueSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(order=order)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class RatingViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """Ratings of the connected student (one per dish, the last one counts)."""

    serializer_class = RatingSerializer
    permission_classes = STUDENT_ONLY

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Rating.objects.none()
        return Rating.objects.filter(student=self.request.user).select_related("dish")

    @extend_schema(request=RatingSerializer, responses={200: RatingSerializer, 201: RatingSerializer}, summary="Noter un plat")
    def create(self, request):
        serializer = RatingSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        dish = serializer.validated_data["dish"]
        # Received = handed over by the caterer, or the pickup day chosen for this dish has come.
        today = timezone.localdate()
        received = (
            OrderLine.objects.filter(dish=dish, order__student=request.user, order__status=Order.Status.CONFIRMED)
            .filter(
                Q(picked_up_at__isnull=False)
                | Q(slot=1, order__menu__delivery_date__lte=today)
                | Q(slot=2, order__menu__second_delivery_date__lte=today)
                | Q(slot=3, order__menu__third_delivery_date__lte=today)
            )
            .exists()
        )
        if not received:
            raise ValidationError("Vous pourrez noter ce plat après l'avoir reçu.")
        rating, created = Rating.objects.update_or_create(
            student=request.user,
            dish=dish,
            defaults={
                "stars": serializer.validated_data["stars"],
                "comment": serializer.validated_data.get("comment", ""),
            },
        )
        return Response(
            RatingSerializer(rating).data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK
        )


# --- Provider space ------------------------------------------------------------------------------


# Reading the grouped orders: the caterer of the menu, and the team. Marking dishes ready or
# handed over: the caterer only (see PROVIDER_ONLY below).
PROVIDER_OR_TEAM = [IsAuthenticated, IsProviderOrAdmin]
PROVIDER_ONLY = [IsAuthenticated, IsProvider]


def provider_menus(user):
    menus = WeeklyMenu.objects.exclude(status=WeeklyMenu.Status.DRAFT).select_related("provider")
    if not user.is_cabas_admin:
        menus = menus.filter(provider__members=user)
    confirmed = Q(orders__status=Order.Status.CONFIRMED)
    return menus.annotate(
        orders_count=Count("orders", filter=confirmed, distinct=True),
        dishes_total=Sum("orders__lines__quantity", filter=confirmed),
    ).order_by("-week_start")


class ProviderMenuListView(APIView):
    permission_classes = PROVIDER_OR_TEAM

    @extend_schema(responses=ProviderMenuSerializer(many=True), summary="Menus du prestataire")
    def get(self, request):
        close_due_menus()
        menus = provider_menus(request.user)
        for menu in menus:
            menu.dishes_total = menu.dishes_total or 0
        return Response(ProviderMenuSerializer(menus, many=True).data)


class ProviderProductionView(APIView):
    permission_classes = PROVIDER_OR_TEAM

    @extend_schema(responses=ProductionSerializer, summary="Commande groupée d'une semaine")
    def get(self, request, pk):
        menu = get_object_or_404(provider_menus(request.user), pk=pk)
        return Response(ProductionSerializer(production_summary(menu)).data)


def schedule_response(menu):
    return Response(ScheduleSerializer(pickup_schedule(menu)).data)


class ProviderScheduleView(APIView):
    """Orders received for a menu: dishes to prepare per pickup day and per point relais."""

    permission_classes = PROVIDER_OR_TEAM

    @extend_schema(responses=ScheduleSerializer, summary="Plats à préparer par jour de retrait et par point relais")
    def get(self, request, pk):
        return schedule_response(get_object_or_404(provider_menus(request.user), pk=pk))


class ProviderMarkReadyView(APIView):
    """The caterer finished a dish for a pickup day: all its orders become "ready"."""

    permission_classes = PROVIDER_ONLY

    @extend_schema(
        request=MarkReadySerializer, responses=ScheduleSerializer, summary="Marquer un plat « prêt » pour un jour de retrait"
    )
    def post(self, request, pk):
        menu = get_object_or_404(provider_menus(request.user), pk=pk)  # 404 for the menu of another caterer
        payload = MarkReadySerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        data = payload.validated_data
        mark_ready(menu, dish_id=data["dish_id"], slot=data["slot"], collection_point_id=data.get("collection_point_id"))
        return schedule_response(menu)


class ProviderLineStatusView(APIView):
    """The caterer moves one dish of one order: ready, then handed over (or back, after a wrong click)."""

    permission_classes = PROVIDER_ONLY

    @extend_schema(
        request=LineStatusSerializer, responses=ScheduleSerializer, summary="Marquer le plat d'une commande « prêt » ou « remis »"
    )
    def post(self, request, pk):
        line = get_object_or_404(
            OrderLine.objects.select_related("order__menu").filter(
                order__status=Order.Status.CONFIRMED, order__menu__provider__members=request.user
            ),
            pk=pk,
        )
        payload = LineStatusSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        set_line_status(line, payload.validated_data["status"])
        return schedule_response(line.order.menu)


class AdminSummaryView(APIView):
    """Key figures of the week for the team (the administrator does not order)."""

    permission_classes = [IsAuthenticated, IsCabasAdmin]

    @extend_schema(responses=AdminSummarySerializer, summary="Chiffres clés de la semaine (équipe)")
    def get(self, request):
        close_due_menus()
        return Response(AdminSummarySerializer(admin_summary()).data)


class ProviderExportView(APIView):
    permission_classes = PROVIDER_OR_TEAM

    @extend_schema(
        parameters=[
            OpenApiParameter(
                "kind", str, enum=["production", "distribution"], description="Bon de production ou liste de remise"
            )
        ],
        responses={(200, "text/csv"): OpenApiTypes.STR},
        summary="Export CSV de la commande groupée",
    )
    def get(self, request, pk):
        menu = get_object_or_404(provider_menus(request.user), pk=pk)
        kind = request.query_params.get("kind", "production")
        summary = production_summary(menu)
        content = distribution_csv(summary) if kind == "distribution" else production_csv(summary)
        filename = f"cabas_{kind}_{menu.week_start:%Y-%m-%d}.csv"
        response = HttpResponse(content, content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response
