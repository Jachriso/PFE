from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from wagtail.rich_text import expand_db_html

from .models import ContentPage


class PageSummarySerializer(serializers.Serializer):
    slug = serializers.CharField()
    title = serializers.CharField()
    show_in_footer = serializers.BooleanField()


class PageDetailSerializer(PageSummarySerializer):
    intro = serializers.CharField()
    body_html = serializers.CharField()
    last_published_at = serializers.DateTimeField(allow_null=True)


def live_pages():
    return ContentPage.objects.live().public().order_by("path")


class PageListView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=PageSummarySerializer(many=True), summary="Pages éditoriales publiées")
    def get(self, request):
        pages = [
            {"slug": p.slug, "title": p.title, "show_in_footer": p.show_in_footer} for p in live_pages()
        ]
        return Response(PageSummarySerializer(pages, many=True).data)


class PageDetailView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=PageDetailSerializer, summary="Contenu d'une page éditoriale")
    def get(self, request, slug):
        page = get_object_or_404(live_pages(), slug=slug)
        data = {
            "slug": page.slug,
            "title": page.title,
            "show_in_footer": page.show_in_footer,
            "intro": page.intro,
            "body_html": expand_db_html(page.body),
            "last_published_at": page.last_published_at,
        }
        return Response(PageDetailSerializer(data).data)
