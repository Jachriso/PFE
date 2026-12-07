"""Cabas recommendation engine: ranks the dishes of the week for one student.

Why not the NLGCL model of StudEat? It learnt from ~200,000 Food.com recipes and
ratings. Cabas offers about 15 dishes a week and has no rating at launch: a graph
model would have nothing to learn from. We keep the scoring of StudEat
(studeat/src/scoring.py) and compute it on the tags of the dishes (content-based),
which works from the first student:

    score(student, dish) = 0.7 x cosine(student vector, dish vector) + 0.3 x popularity(dish)

    dish vector     binary vector of the dish tags (riz, épicé, cuisine indienne...)
    student vector  "fold-in", as in StudEat: tags chosen in the profile (weight 1)
                    + mean vector of the dishes the student rated 4-5 (weight 1)
                    - 0.5 x mean vector of the dishes rated 1-2
    popularity      dishes ordered over the last 8 weeks + 2 x good ratings - 2 x bad
                    ratings, then log1p and rescaled to [0, 1] over the menu (pop01 of StudEat)

Hard rules come first (no ML): the diet and the declared allergies exclude a dish.
Adjustments after the score: -0.15 if a portion costs more than the budget per meal
(weekly budget / (dishes per week x 5)),
-0.30 if the student rated it 1-2, +0.10 if they rated it 4-5.
Cold start (no taste, no rating): popularity only, as in StudEat.

Once Cabas has thousands of ratings, the collaborative model of StudEat can replace
the cosine part (same formula, same weights).
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal

from django.db.models import Avg, Count, Q, Sum
from django.utils import timezone

from accounts.models import StudentProfile, get_profile
from catalogue.models import Diet, Dish, Tag, diet_allows
from ordering.models import MenuItem, Order, OrderLine, Rating, WeeklyMenu

W_COS, W_POP = 0.7, 0.3  # same weights as studeat/src/scoring.py
POPULARITY_WINDOW_DAYS = 56
BUDGET_PENALTY = 0.15
DISLIKE_PENALTY = 0.30
LIKE_BONUS = 0.10
CHEAP_RATIO = Decimal("0.85")
OVER_BUDGET_RATIO = Decimal("1.10")
HIGH_PROTEIN_G = 30


@dataclass
class Recommendation:
    menu_item: MenuItem
    score: float = 0.0
    match: float = 0.0
    popularity: float = 0.0
    compatible: bool = True
    reasons: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    my_rating: int | None = None
    avg_rating: float | None = None
    ratings_count: int = 0
    remaining: int | None = None
    rank: int = 0

    @property
    def available(self) -> bool:
        return self.remaining is None or self.remaining > 0


# --- Maths (pure functions, tested in reco/tests.py) -------------------------------------


def cosine(a: dict[str, float], b: dict[str, float]) -> float:
    if not a or not b:
        return 0.0
    dot = sum(value * b.get(key, 0.0) for key, value in a.items())
    norm_a = math.sqrt(sum(v * v for v in a.values()))
    norm_b = math.sqrt(sum(v * v for v in b.values()))
    return dot / (norm_a * norm_b) if norm_a and norm_b else 0.0


def pop01(raw: dict[int, float]) -> dict[int, float]:
    """log1p(popularity) rescaled to [0, 1] (same as pop01 in studeat/src/scoring.py)."""
    if not raw:
        return {}
    logs = {key: math.log1p(max(value, 0.0)) for key, value in raw.items()}
    low, high = min(logs.values()), max(logs.values())
    span = high - low
    return {key: (value - low) / span if span > 0 else 0.0 for key, value in logs.items()}


def dish_vector(dish: Dish) -> dict[str, float]:
    return {tag.slug: 1.0 for tag in dish.tags.all()}


def student_vector(liked_tags: list[str], rated: list[tuple[Dish, int]]) -> dict[str, float]:
    vector: dict[str, float] = defaultdict(float)
    for slug in liked_tags:
        vector[slug] += 1.0
    liked = [dish_vector(d) for d, stars in rated if stars >= 4]
    disliked = [dish_vector(d) for d, stars in rated if stars <= 2]
    for group, weight in ((liked, 1.0), (disliked, -0.5)):
        for vec in group:
            for key, value in vec.items():
                vector[key] += weight * value / len(group)
    return {key: value for key, value in vector.items() if abs(value) > 1e-9}


# --- Database ------------------------------------------------------------------------------


def popularity_stats(dish_ids: list[int]) -> tuple[dict[int, float], dict[int, tuple[float | None, int]]]:
    """Raw popularity of each dish, and its (mean rating, number of ratings)."""
    since = timezone.now() - timedelta(days=POPULARITY_WINDOW_DAYS)
    portions = dict(
        OrderLine.objects.filter(
            dish_id__in=dish_ids, order__status=Order.Status.CONFIRMED, order__created_at__gte=since
        )
        .values("dish_id")
        .annotate(n=Sum("quantity"))
        .values_list("dish_id", "n")
    )
    ratings = {
        row["dish_id"]: row
        for row in Rating.objects.filter(dish_id__in=dish_ids)
        .values("dish_id")
        .annotate(
            good=Count("id", filter=Q(stars__gte=4)),
            bad=Count("id", filter=Q(stars__lte=2)),
            avg=Avg("stars"),
            n=Count("id"),
        )
    }
    raw, rating_info = {}, {}
    for dish_id in dish_ids:
        r = ratings.get(dish_id, {})
        raw[dish_id] = float(portions.get(dish_id, 0) + 2 * r.get("good", 0) - 2 * r.get("bad", 0))
        rating_info[dish_id] = (round(r["avg"], 1) if r.get("avg") else None, r.get("n", 0))
    return raw, rating_info


def incompatibilities(dish: Dish, profile: StudentProfile, allergen_ids: set[int]) -> list[str]:
    reasons = []
    if not diet_allows(dish, profile.diet):
        reasons.append(f"Ne convient pas à votre régime ({Diet(profile.diet).label.lower()})")
    allergens = [a.name.lower() for a in dish.allergens.all() if a.id in allergen_ids]
    if allergens:
        reasons.append("Contient : " + ", ".join(allergens))
    return reasons


def recommend(menu: WeeklyMenu, user, profile: StudentProfile | None = None) -> list[Recommendation]:
    """All the dishes of the menu, ranked for this student (compatible and available first)."""
    profile = profile or get_profile(user)
    items = list(
        menu.items.select_related("dish", "dish__image").prefetch_related("dish__tags", "dish__allergens")
    )
    if not items:
        return []

    my_ratings = dict(Rating.objects.filter(student=user).values_list("dish_id", "stars"))
    rated_dishes = Dish.objects.filter(id__in=my_ratings).prefetch_related("tags")
    liked_tags = list(profile.liked_tags.values_list("slug", flat=True))
    student_vec = student_vector(liked_tags, [(d, my_ratings[d.id]) for d in rated_dishes])
    tag_names = dict(Tag.objects.values_list("slug", "name"))
    allergen_ids = set(profile.allergens.values_list("id", flat=True))
    budget_per_meal = profile.budget_per_meal

    raw_pop, rating_info = popularity_stats([item.dish_id for item in items])
    popularity = pop01(raw_pop)
    ordered_by_others = dict(
        OrderLine.objects.filter(menu_item__menu=menu, order__status=Order.Status.CONFIRMED)
        .exclude(order__student=user)
        .values("menu_item_id")
        .annotate(n=Sum("quantity"))
        .values_list("menu_item_id", "n")
    )

    recommendations = []
    for item in items:
        dish = item.dish
        dish_vec = dish_vector(dish)
        rec = Recommendation(menu_item=item)
        rec.match = cosine(student_vec, dish_vec) if student_vec else 0.0
        rec.popularity = popularity.get(dish.id, 0.0)
        rec.avg_rating, rec.ratings_count = rating_info.get(dish.id, (None, 0))
        rec.my_rating = my_ratings.get(dish.id)
        if item.max_dishes is not None:
            rec.remaining = max(item.max_dishes - ordered_by_others.get(item.id, 0), 0)

        # Score: StudEat formula, or popularity alone for a brand-new student.
        rec.score = W_COS * rec.match + W_POP * rec.popularity if student_vec else rec.popularity

        price = item.price_per_meal  # a dish = 5 portions: compare the price of one meal
        if price > budget_per_meal * OVER_BUDGET_RATIO:
            rec.score -= BUDGET_PENALTY
            rec.warnings.append(f"Au-dessus de votre budget par repas ({budget_per_meal} €)")
        if rec.my_rating is not None and rec.my_rating <= 2:
            rec.score -= DISLIKE_PENALTY
            rec.warnings.append(f"Vous l'aviez noté {rec.my_rating}/5")
        elif rec.my_rating is not None and rec.my_rating >= 4:
            rec.score += LIKE_BONUS
            rec.reasons.append(f"Vous l'avez noté {rec.my_rating}/5")

        shared = sorted(
            (slug for slug in dish_vec if student_vec.get(slug, 0) > 0),
            key=lambda slug: -student_vec[slug],
        )[:2]
        if shared:
            rec.reasons.append("Vous aimez : " + ", ".join(tag_names.get(s, s).lower() for s in shared))
        if rec.popularity >= 0.75 and raw_pop.get(dish.id, 0) > 0:
            rec.reasons.append("Très commandé par les étudiants")
        if price <= budget_per_meal * CHEAP_RATIO:
            rec.reasons.append("Petit prix pour votre budget")
        if dish.proteins_g is not None and dish.proteins_g >= HIGH_PROTEIN_G:
            rec.reasons.append("Riche en protéines")

        blockers = incompatibilities(dish, profile, allergen_ids)
        if blockers:
            rec.compatible = False
            rec.warnings = blockers + rec.warnings
        if not rec.available:
            rec.warnings.insert(0, "Complet cette semaine")
        recommendations.append(rec)

    recommendations.sort(key=lambda r: (not r.compatible, not r.available, -r.score, r.menu_item.unit_price))
    for rank, rec in enumerate(recommendations, start=1):
        rec.rank = rank
    return recommendations


def suggest_basket(
    recommendations: list[Recommendation],
    dishes_per_week: int,
    weekly_budget: Decimal,
    delivery_fee: Decimal = Decimal("0"),
    slots: int | None = None,
) -> list[tuple[MenuItem, int, int]]:
    """A ready-made week: (menu item, number of dishes, pickup slot), within the budget.

    Picks `dishes_per_week` whole dishes of 5 portions, best ranked first, a different dish
    each time when possible (the meat dish and the vegetarian dish), and only if the price of
    the dish still fits in what is left of the weekly budget. The 1st dish is picked up at
    slot 1, the 2nd at slot 2 (a dish keeps 3 days), when the menu has 2 slots.
    """
    pool = [
        r for r in recommendations
        if r.compatible and r.available and not (r.my_rating is not None and r.my_rating <= 2)
    ]
    if not pool or dishes_per_week <= 0:
        return []
    if slots is None:
        slots = len(pool[0].menu_item.menu.slots)
    budget_left = Decimal(weekly_budget) - Decimal(delivery_fee)
    taken: dict[int, int] = {}
    picks: list[MenuItem] = []
    for _ in range(dishes_per_week):
        # Variety first: dishes not picked yet, in the order of the ranking.
        candidates = [r for r in pool if r.menu_item.id not in taken] + [r for r in pool if r.menu_item.id in taken]
        for r in candidates:
            item = r.menu_item
            left = None if r.remaining is None else r.remaining - taken.get(item.id, 0)
            if (left is None or left > 0) and item.unit_price <= budget_left:
                picks.append(item)
                taken[item.id] = taken.get(item.id, 0) + 1
                budget_left -= item.unit_price
                break
        else:
            break  # nothing fits in the budget any more
    lines: dict[tuple[int, int], list] = {}
    for index, item in enumerate(picks):
        slot = min(index + 1, max(slots, 1))
        key = (item.id, slot)
        if key in lines:
            lines[key][1] += 1
        else:
            lines[key] = [item, 1, slot]
    return [tuple(line) for line in lines.values()]
