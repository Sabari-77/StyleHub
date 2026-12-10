-- StyleHub Database Schema
CREATE DATABASE IF NOT EXISTS stylehub;
USE stylehub;

CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    password VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS products (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    category VARCHAR(100) NOT NULL,
    price DECIMAL(10,2) NOT NULL,
    description TEXT,
    image_url VARCHAR(255),
    stock INT DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS orders (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT,
    user_name VARCHAR(100),
    user_email VARCHAR(100),
    product_id INT,
    product_name VARCHAR(200),
    quantity INT DEFAULT 1,
    total_price DECIMAL(10,2),
    status VARCHAR(50) DEFAULT 'Pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS contacts (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100),
    email VARCHAR(100),
    message TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS newsletter (
    id INT AUTO_INCREMENT PRIMARY KEY,
    email VARCHAR(100) UNIQUE NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS admins (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    password VARCHAR(255) NOT NULL
);

INSERT IGNORE INTO admins (username, password) VALUES ('admin', 'admin123');

INSERT IGNORE INTO products (id, name, category, price, description, image_url, stock) VALUES
(1, 'Classic White Shirt', 'Men', 29.99, 'Premium cotton classic white shirt for everyday wear.', 'https://images.unsplash.com/photo-1596755094514-f87e34085b2c?w=400', 50),
(2, 'Floral Summer Dress', 'Women', 49.99, 'Beautiful floral print summer dress, lightweight and breezy.', 'https://images.unsplash.com/photo-1572804013309-59a88b7e92f1?w=400', 30),
(3, 'Denim Jacket', 'Men', 79.99, 'Stylish denim jacket perfect for casual outings.', 'https://images.unsplash.com/photo-1601333144130-8cbb312386b6?w=400', 25),
(4, 'Slim Fit Jeans', 'Men', 59.99, 'Comfortable slim fit jeans in dark wash.', 'https://images.unsplash.com/photo-1542272604-787c3835535d?w=400', 40),
(5, 'Elegant Evening Gown', 'Women', 129.99, 'Sophisticated evening gown for special occasions.', 'https://images.unsplash.com/photo-1566479179817-0b3e8e7f05c0?w=400', 15),
(6, 'Casual Polo Tee', 'Men', 24.99, 'Classic polo t-shirt in multiple colors.', 'https://images.unsplash.com/photo-1625910513630-e1e4d2a2e75f?w=400', 60),
(7, 'Kids Cartoon Hoodie', 'Kids', 34.99, 'Cute and cozy cartoon print hoodie for kids.', 'https://images.unsplash.com/photo-1519238263530-99bdd11df2ea?w=400', 35),
(8, 'Striped Midi Skirt', 'Women', 39.99, 'Trendy striped midi skirt, versatile for any occasion.', 'https://images.unsplash.com/photo-1583496661160-fb5886a0aaaa?w=400', 20),
(9, 'Sports Track Pants', 'Men', 44.99, 'Comfortable track pants for sports and casual wear.', 'https://images.unsplash.com/photo-1606902965551-dce093cda6e7?w=400', 45),
(10, 'Girls Party Dress', 'Kids', 44.99, 'Pretty party dress for little girls with bow detail.', 'https://images.unsplash.com/photo-1518831959646-742c3a14ebf7?w=400', 20),
(11, 'Leather Belt', 'Accessories', 19.99, 'Genuine leather belt with classic buckle.', 'https://images.unsplash.com/photo-1553062407-98eeb64c6a62?w=400', 80),
(12, 'Woolen Scarf', 'Accessories', 22.99, 'Soft woolen scarf in assorted patterns.', 'https://images.unsplash.com/photo-1601924994987-69e26d50dc26?w=400', 55);
