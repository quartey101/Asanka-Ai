menu = {
    'appetizer': {
        'Spicy Turkey': 10.00,
        'Beef Suya': 10.00,
        'Spring Rolls': 10.00,
    },
    'entree': {
        'jollof rice': 16.00,
        'waakye': 16.00,
        'volta special': 19.00,
    },
    'side dish': {
        'soup': 10.00,
        'bowl of rice': 3.00,
        'grilled tilapia': 15.00,
    },
    'dessert': {
        'fan milk': 3.50,
        'meat pie': 3.00,
        'rock buns': 3.00,
    },
    'beverages': {
        'Malta Guinness': 10.00,
        'Ghana fanta': 3.50,
        'ginger beer': 4.00,
    },
    'alcohol': {
        'Guinness': 10.00,
        'Palm wine': 10.00,
        'club': 10.00,
    },
    'snacks': {
        'Ghana chips': 3.00,
        'chin chin': 3.00,
        'plantain chips': 3.50,
    }
}

print("Our Entrees are: ")
for key, value in menu['entree'].items():
    print(f"{key} - ${value}")