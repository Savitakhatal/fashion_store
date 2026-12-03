from pathlib import Path
import shutil

from django.conf import settings
from django.db import migrations


def seed_categories_and_link_products(apps, schema_editor):
    Category = apps.get_model('store', 'Category')
    Product = apps.get_model('store', 'Product')

    media_categories_dir = Path(settings.MEDIA_ROOT) / 'categories'
    media_categories_dir.mkdir(parents=True, exist_ok=True)
    static_images_dir = Path(settings.BASE_DIR) / 'static' / 'images'

    seed_data = [
        {
            'slug': 'women',
            'name': 'Women',
            'description': 'Refined silhouettes, breathable everyday staples, and timeless occasionwear designed for effortless style.',
            'display_order': 1,
            'source_image': 'IM1.jpeg',
            'dest_image': 'women-collection.jpeg',
        },
        {
            'slug': 'men',
            'name': 'Men',
            'description': 'Sharp tailoring, versatile layers, and monochrome wardrobe essentials crafted for modern comfort.',
            'display_order': 2,
            'source_image': 'slide2.webp',
            'dest_image': 'men-collection.webp',
        },
        {
            'slug': 'kids',
            'name': 'Kids',
            'description': 'Playful comfort meets considered everyday dressing with soft, durable styles for every young trendsetter.',
            'display_order': 3,
            'source_image': 'slide3.webp',
            'dest_image': 'kids-collection.webp',
        },
    ]

    category_map = {}
    for item in seed_data:
        image_rel = ''
        src = static_images_dir / item['source_image']
        dst = media_categories_dir / item['dest_image']
        if src.exists():
            if not dst.exists():
                shutil.copy2(src, dst)
            image_rel = f"categories/{item['dest_image']}"

        cat, created = Category.objects.get_or_create(
            slug=item['slug'],
            defaults={
                'name': item['name'],
                'description': item['description'],
                'display_order': item['display_order'],
                'image': image_rel,
                'is_active': True,
            },
        )
        if not created and not cat.image and image_rel:
            cat.image = image_rel
            if not cat.description:
                cat.description = item['description']
            cat.save(update_fields=['image', 'description'])
        category_map[item['slug']] = cat

    for product in Product.objects.all():
        slug = (product.category or '').strip().lower()
        if not slug:
            continue
        cat = category_map.get(slug)
        if cat is None:
            cat, _ = Category.objects.get_or_create(
                slug=slug,
                defaults={'name': slug.replace('-', ' ').title(), 'is_active': True},
            )
            category_map[slug] = cat
        if product.category_item_id != cat.pk:
            product.category_item_id = cat.pk
            product.save(update_fields=['category_item'])


def unlink_categories(apps, schema_editor):
    Product = apps.get_model('store', 'Product')
    Product.objects.update(category_item=None)


class Migration(migrations.Migration):

    dependencies = [
        ('store', '0009_category_alter_product_category_and_more'),
    ]

    operations = [
        migrations.RunPython(seed_categories_and_link_products, unlink_categories),
    ]
