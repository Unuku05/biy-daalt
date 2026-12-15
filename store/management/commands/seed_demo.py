from django.core.management.base import BaseCommand
from store.models import Category, Product

class Command(BaseCommand):
    help = 'Create 12 demo products for Lab 7 pagination'
    def handle(self,*args,**kwargs):
        catalog = [
            ('Electronics', 'electronics', (7, 8, 9, 11)),
            ('Clothes', 'clothes', (1, 2, 3, 12)),
            ('Accessories', 'accessories', (4, 5, 6, 10)),
        ]
        descriptions = {
            1: 'Blue short-sleeve polo shirt with a button collar.',
            2: 'Brown hooded jacket with front pockets.',
            3: 'Blue denim shorts with front and back pockets.',
            4: 'Blue backpack with carry handles and a front pocket.',
            5: 'Brown Apple laptop sleeve.',
            6: 'Grey upholstered armchair.',
            7: 'Black smartwatch with a digital display.',
            8: 'White wireless earbuds with a charging case.',
            9: 'Black over-ear headphones.',
            10: 'Digital thermostat with a temperature display.',
            11: 'Compact action camera with a front display.',
            12: 'Blue high-top lace-up sneakers.',
        }
        for j, (name, slug, images) in enumerate(catalog):
            category,_ = Category.objects.get_or_create(slug=slug,defaults={'name':name})
            for i, image_number in enumerate(images, start=1):
                n=j*4+i
                image = f'{image_number}.jpg'
                product, created = Product.objects.get_or_create(name=f'{name} product {i}',defaults={
                    'category':category,'price':49+n*10,'image':image,
                    'description': descriptions[image_number]})
                updated_fields = []
                if not created and product.image != image:
                    product.image = image
                    updated_fields.append('image')
                if not product.description:
                    product.description = descriptions[image_number]
                    updated_fields.append('description')
                if updated_fields:
                    product.save(update_fields=updated_fields)
        self.stdout.write(self.style.SUCCESS('Created or updated demo products (12 total).'))
