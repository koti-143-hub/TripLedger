-- ============================================================================
-- BudgetTrip: A Budget-Friendly Travel Planning and Cost Estimation System
-- Normalized MySQL Schema & Realistic Indian Reference Dataset
-- Note: All stored fares and tariffs are estimated/reference values for
-- deterministic budget planning, not live provider availability or pricing.
-- ============================================================================

CREATE DATABASE IF NOT EXISTS budgettrip
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE budgettrip;

-- Drop in reverse dependency order for clean re-import
SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS trip_places;
DROP TABLE IF EXISTS trips;
DROP TABLE IF EXISTS local_transport;
DROP TABLE IF EXISTS tourist_places;
DROP TABLE IF EXISTS restaurants;
DROP TABLE IF EXISTS hotels;
DROP TABLE IF EXISTS transportation;
DROP TABLE IF EXISTS routes;
DROP TABLE IF EXISTS destinations;
DROP TABLE IF EXISTS users;
SET FOREIGN_KEY_CHECKS = 1;

-- 1. Users Table
CREATE TABLE users (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(150) NOT NULL UNIQUE,
    password VARCHAR(255) NOT NULL,
    phone VARCHAR(20) NOT NULL,
    role ENUM('user', 'admin') NOT NULL DEFAULT 'user',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_users_email (email)
) ENGINE=InnoDB;

-- 2. Destinations Table
CREATE TABLE destinations (
    destination_id INT AUTO_INCREMENT PRIMARY KEY,
    destination_name VARCHAR(100) NOT NULL UNIQUE,
    state VARCHAR(100) NOT NULL,
    country VARCHAR(80) NOT NULL DEFAULT 'India',
    description TEXT NOT NULL,
    best_time_to_visit VARCHAR(120) NOT NULL,
    latitude DECIMAL(9, 6) NOT NULL,
    longitude DECIMAL(9, 6) NOT NULL,
    image VARCHAR(255) NOT NULL,
    INDEX idx_destinations_name (destination_name)
) ENGINE=InnoDB;

-- 3. Routes Table
CREATE TABLE routes (
    route_id INT AUTO_INCREMENT PRIMARY KEY,
    source VARCHAR(100) NOT NULL,
    destination VARCHAR(100) NOT NULL,
    destination_id INT NOT NULL,
    distance INT NOT NULL COMMENT 'Approximate road/rail distance in km',
    estimated_duration VARCHAR(50) NOT NULL,
    source_lat DECIMAL(9, 6) NOT NULL,
    source_lng DECIMAL(9, 6) NOT NULL,
    dest_lat DECIMAL(9, 6) NOT NULL,
    dest_lng DECIMAL(9, 6) NOT NULL,
    UNIQUE KEY uq_route_src_dest (source, destination),
    INDEX idx_routes_lookup (source, destination),
    CONSTRAINT fk_routes_destination
        FOREIGN KEY (destination_id) REFERENCES destinations(destination_id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB;

-- 4. Transportation Table
CREATE TABLE transportation (
    transport_id INT AUTO_INCREMENT PRIMARY KEY,
    route_id INT NOT NULL,
    transport_type ENUM('Train', 'Bus', 'Car') NOT NULL,
    operator_name VARCHAR(150) NOT NULL,
    departure VARCHAR(30) NOT NULL,
    arrival VARCHAR(30) NOT NULL,
    duration VARCHAR(40) NOT NULL,
    price_per_person DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
    price_per_vehicle DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
    priority INT NOT NULL DEFAULT 1,
    INDEX idx_transport_route_type (route_id, transport_type, priority),
    CONSTRAINT fk_transport_route
        FOREIGN KEY (route_id) REFERENCES routes(route_id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB;

-- 5. Hotels Table
CREATE TABLE hotels (
    hotel_id INT AUTO_INCREMENT PRIMARY KEY,
    destination_id INT NOT NULL,
    hotel_name VARCHAR(150) NOT NULL,
    category VARCHAR(60) NOT NULL,
    price_per_night DECIMAL(10, 2) NOT NULL,
    persons_per_room INT NOT NULL DEFAULT 2,
    rating DECIMAL(3, 1) NOT NULL DEFAULT 4.0,
    location VARCHAR(150) NOT NULL,
    facilities VARCHAR(255) NOT NULL,
    contact VARCHAR(50) NOT NULL,
    priority INT NOT NULL DEFAULT 1,
    latitude DECIMAL(9, 6) NOT NULL,
    longitude DECIMAL(9, 6) NOT NULL,
    image VARCHAR(255) NOT NULL,
    INDEX idx_hotels_dest_sort (destination_id, priority, rating, price_per_night),
    CONSTRAINT fk_hotels_destination
        FOREIGN KEY (destination_id) REFERENCES destinations(destination_id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB;

-- 6. Restaurants Table
CREATE TABLE restaurants (
    restaurant_id INT AUTO_INCREMENT PRIMARY KEY,
    destination_id INT NOT NULL,
    restaurant_name VARCHAR(150) NOT NULL,
    cuisine VARCHAR(100) NOT NULL,
    meal_type VARCHAR(80) NOT NULL,
    price_per_person DECIMAL(10, 2) NOT NULL COMMENT 'Estimated daily meal cost per person in INR',
    rating DECIMAL(3, 1) NOT NULL DEFAULT 4.0,
    location VARCHAR(150) NOT NULL,
    priority INT NOT NULL DEFAULT 1,
    latitude DECIMAL(9, 6) NOT NULL,
    longitude DECIMAL(9, 6) NOT NULL,
    image VARCHAR(255) NOT NULL,
    INDEX idx_restaurants_dest_sort (destination_id, priority, rating, price_per_person),
    CONSTRAINT fk_restaurants_destination
        FOREIGN KEY (destination_id) REFERENCES destinations(destination_id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB;

-- 7. Tourist Places Table
CREATE TABLE tourist_places (
    place_id INT AUTO_INCREMENT PRIMARY KEY,
    destination_id INT NOT NULL,
    place_name VARCHAR(150) NOT NULL,
    category VARCHAR(80) NOT NULL,
    entry_fee DECIMAL(10, 2) NOT NULL DEFAULT 0.00 COMMENT 'Per-person reference entry fee in INR',
    visit_duration VARCHAR(50) NOT NULL,
    rating DECIMAL(3, 1) NOT NULL DEFAULT 4.2,
    location VARCHAR(150) NOT NULL,
    priority INT NOT NULL DEFAULT 1,
    latitude DECIMAL(9, 6) NOT NULL,
    longitude DECIMAL(9, 6) NOT NULL,
    image VARCHAR(255) NOT NULL,
    description TEXT NOT NULL,
    INDEX idx_places_dest_sort (destination_id, priority, rating, entry_fee),
    CONSTRAINT fk_places_destination
        FOREIGN KEY (destination_id) REFERENCES destinations(destination_id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB;

-- 8. Local Transport Table
CREATE TABLE local_transport (
    local_transport_id INT AUTO_INCREMENT PRIMARY KEY,
    destination_id INT NOT NULL,
    transport_type VARCHAR(100) NOT NULL,
    minimum_fare DECIMAL(10, 2) NOT NULL,
    per_km_charge DECIMAL(10, 2) NOT NULL,
    priority INT NOT NULL DEFAULT 1,
    INDEX idx_local_transport_dest (destination_id, priority),
    CONSTRAINT fk_local_transport_destination
        FOREIGN KEY (destination_id) REFERENCES destinations(destination_id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB;

-- 9. Trips Table
CREATE TABLE trips (
    trip_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    source VARCHAR(100) NOT NULL,
    destination VARCHAR(100) NOT NULL,
    number_of_people INT NOT NULL,
    number_of_days INT NOT NULL,
    budget DECIMAL(12, 2) NOT NULL,
    transport_id INT NULL,
    hotel_id INT NULL,
    restaurant_id INT NULL,
    local_transport_id INT NULL,
    transport_cost DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    hotel_cost DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    food_cost DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    place_cost DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    local_transport_cost DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    misc_cost DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    total_cost DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    remaining_budget DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    trip_status VARCHAR(40) NOT NULL DEFAULT 'Affordable',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_trips_user (user_id, created_at),
    CONSTRAINT fk_trips_user
        FOREIGN KEY (user_id) REFERENCES users(user_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_trips_transport
        FOREIGN KEY (transport_id) REFERENCES transportation(transport_id)
        ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT fk_trips_hotel
        FOREIGN KEY (hotel_id) REFERENCES hotels(hotel_id)
        ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT fk_trips_restaurant
        FOREIGN KEY (restaurant_id) REFERENCES restaurants(restaurant_id)
        ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT fk_trips_local_transport
        FOREIGN KEY (local_transport_id) REFERENCES local_transport(local_transport_id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB;

-- 10. Trip Places Table
CREATE TABLE trip_places (
    trip_place_id INT AUTO_INCREMENT PRIMARY KEY,
    trip_id INT NOT NULL,
    place_id INT NOT NULL,
    visit_date INT NOT NULL DEFAULT 1 COMMENT 'Day number in itinerary (1..N)',
    visit_order INT NOT NULL DEFAULT 1,
    INDEX idx_trip_places_trip (trip_id, visit_date, visit_order),
    CONSTRAINT fk_trip_places_trip
        FOREIGN KEY (trip_id) REFERENCES trips(trip_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_trip_places_place
        FOREIGN KEY (place_id) REFERENCES tourist_places(place_id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB;

-- ============================================================================
-- SEED DATA (Realistic Indian Reference Travel Data)
-- ============================================================================

-- Demo Users (passwords hashed with Werkzeug pbkdf2:sha256)
-- Admin: admin@budgettrip.in / Admin@123
-- Traveller: traveller@budgettrip.in / Travel@123
INSERT INTO users (name, email, password, phone, role) VALUES
('BudgetTrip Administrator', 'admin@budgettrip.in', 'pbkdf2:sha256:1000000$g7uJZYaN5O4fqV5s$f058aeabca3e0be3e4e432969ce96989ce33f70138182d6d796a46d13d1f4d0d', '9848012345', 'admin'),
('Koteswara Rao M', 'traveller@budgettrip.in', 'pbkdf2:sha256:1000000$Gf0DLHsrE1IkBpQr$707a7a65054c961371b84fdb8cb51b58bf8c8d23bcfecdd3f32567a385ef1529', '9848054321', 'user');

-- Destinations (6 Indian Destinations)
INSERT INTO destinations (destination_id, destination_name, state, country, description, best_time_to_visit, latitude, longitude, image) VALUES
(1, 'Goa', 'Goa', 'India', 'Sunlit Konkan coastline pairing Portuguese-era forts, serene palms, Old Goa heritage churches, and affordable beachside shacks.', 'November to February', 15.490930, 73.827850, '/static/images/dest-goa.jpg'),
(2, 'Jaipur', 'Rajasthan', 'India', 'The Pink City of sandstone hill forts, astronomical observatories, vibrant craft bazaars, and authentic Rajasthani thali kitchens.', 'October to March', 26.912434, 75.787271, '/static/images/dest-jaipur.jpg'),
(3, 'Coorg', 'Karnataka', 'India', 'Misty Western Ghats coffee estates, cascading forest waterfalls, heritage Kodava homestays, and cool hilltop viewpoints.', 'October to May', 12.424420, 75.738230, '/static/images/dest-coorg.jpg'),
(4, 'Pondicherry', 'Puducherry', 'India', 'A coastal promenade town blending mustard-walled French Quarter lanes, tranquil Auroville gardens, and seaside cafes.', 'October to March', 11.941592, 79.808313, '/static/images/dest-pondicherry.jpg'),
(5, 'Munnar', 'Kerala', 'India', 'Emerald tea terraces draped across the High Ranges, winding mountain passes, spice gardens, and tranquil reservoirs.', 'September to March', 10.088933, 77.059525, '/static/images/dest-munnar.jpg'),
(6, 'Ooty', 'Tamil Nadu', 'India', 'Classic Nilgiri hill station featuring colonial botanical gardens, eucalyptus ridges, mountain rail views, and misty lakes.', 'October to June', 11.410204, 76.695032, '/static/images/dest-ooty.jpg');

-- Routes (16 Major Indian Corridors)
INSERT INTO routes (route_id, source, destination, destination_id, distance, estimated_duration, source_lat, source_lng, dest_lat, dest_lng) VALUES
(1,  'Hyderabad',  'Goa',         1, 660,  '13h 30m', 17.385044, 78.486671, 15.490930, 73.827850),
(2,  'Bengaluru',  'Goa',         1, 560,  '11h 15m', 12.971599, 77.594563, 15.490930, 73.827850),
(3,  'Mumbai',     'Goa',         1, 585,  '10h 45m', 19.075984, 72.877656, 15.490930, 73.827850),
(4,  'Pune',       'Goa',         1, 450,  '09h 00m', 18.520430, 73.856744, 15.490930, 73.827850),
(5,  'Delhi',      'Jaipur',      2, 280,  '05h 15m', 28.613939, 77.209021, 26.912434, 75.787271),
(6,  'Mumbai',     'Jaipur',      2, 1140, '17h 30m', 19.075984, 72.877656, 26.912434, 75.787271),
(7,  'Bengaluru',  'Coorg',       3, 265,  '05h 45m', 12.971599, 77.594563, 12.424420, 75.738230),
(8,  'Mysuru',     'Coorg',       3, 115,  '02h 45m', 12.295810, 76.639381, 12.424420, 75.738230),
(9,  'Tirupati',   'Coorg',       3, 490,  '09h 30m', 13.628756, 79.419179, 12.424420, 75.738230),
(10, 'Chennai',    'Pondicherry', 4, 155,  '03h 15m', 13.082680, 80.270718, 11.941592, 79.808313),
(11, 'Bengaluru',  'Pondicherry', 4, 310,  '06h 30m', 12.971599, 77.594563, 11.941592, 79.808313),
(12, 'Tirupati',   'Pondicherry', 4, 245,  '05h 00m', 13.628756, 79.419179, 11.941592, 79.808313),
(13, 'Kochi',      'Munnar',      5, 130,  '04h 00m',  9.931233, 76.267304, 10.088933, 77.059525),
(14, 'Bengaluru',  'Munnar',      5, 470,  '09h 45m', 12.971599, 77.594563, 10.088933, 77.059525),
(15, 'Bengaluru',  'Ooty',        6, 270,  '06h 15m', 12.971599, 77.594563, 11.410204, 76.695032),
(16, 'Chennai',    'Ooty',        6, 535,  '10h 15m', 13.082680, 80.270718, 11.410204, 76.695032),
(17, 'Tirupati',   'Ooty',        6, 435,  '08h 45m', 13.628756, 79.419179, 11.410204, 76.695032);

-- Transportation Options (Train, Bus, Car across all routes; estimated/reference fares)
INSERT INTO transportation (route_id, transport_type, operator_name, departure, arrival, duration, price_per_person, price_per_vehicle, priority) VALUES
-- Route 1: Hyderabad -> Goa
(1, 'Train', 'Vasco-da-Gama Express (Sleeper)', '09:15', '00:45 (+1)', '15h 30m', 520.00, 0.00, 1),
(1, 'Train', 'Kacheguda Vasco Exp (3AC)', '21:10', '12:20 (+1)', '15h 10m', 1380.00, 0.00, 2),
(1, 'Bus',   'TSRTC Garuda AC Sleeper', '17:30', '07:00 (+1)', '13h 30m', 1250.00, 0.00, 1),
(1, 'Bus',   'Konkan Express Non-AC Sleeper', '18:15', '08:00 (+1)', '13h 45m', 920.00, 0.00, 2),
(1, 'Car',   'Sedan / Compact MPV (Reference)', '06:00', '19:30', '13h 30m', 0.00, 9800.00, 1),
(1, 'Car',   'Innova Family SUV (Reference)', '06:00', '19:15', '13h 15m', 0.00, 13400.00, 2),
-- Route 2: Bengaluru -> Goa
(2, 'Train', 'Vasco Express (Sleeper)', '14:30', '04:45 (+1)', '14h 15m', 460.00, 0.00, 1),
(2, 'Bus',   'KSRTC Airavat Club Class', '20:30', '07:45 (+1)', '11h 15m', 1150.00, 0.00, 1),
(2, 'Car',   'Hatchback / Sedan (Reference)', '06:00', '17:15', '11h 15m', 0.00, 8400.00, 1),
-- Route 3: Mumbai -> Goa
(3, 'Train', 'Konkan Kanya Express (Sleeper)', '23:05', '10:50 (+1)', '11h 45m', 450.00, 0.00, 1),
(3, 'Train', 'Mandovi Express (AC Chair Car)', '07:10', '18:45', '11h 35m', 980.00, 0.00, 2),
(3, 'Bus',   'MSRTC Shivneri AC Volvo', '19:30', '07:15 (+1)', '11h 45m', 1100.00, 0.00, 1),
(3, 'Car',   'Highway Sedan (Reference)', '06:00', '16:45', '10h 45m', 0.00, 8900.00, 1),
-- Route 4: Pune -> Goa
(4, 'Train', 'Goa Express (Sleeper)', '16:35', '05:20 (+1)', '12h 45m', 410.00, 0.00, 1),
(4, 'Bus',   'MSRTC Sleeper Coach', '21:00', '06:30 (+1)', '09h 30m', 880.00, 0.00, 1),
(4, 'Car',   'Compact Sedan (Reference)', '06:30', '15:30', '09h 00m', 0.00, 7200.00, 1),
-- Route 5: Delhi -> Jaipur
(5, 'Train', 'Ajmer Shatabdi (Chair Car)', '06:05', '10:35', '04h 30m', 690.00, 0.00, 1),
(5, 'Train', 'Double Decker Express', '17:35', '22:00', '04h 25m', 480.00, 0.00, 2),
(5, 'Bus',   'RSRTC Volvo AC Express', '07:00', '12:15', '05h 15m', 580.00, 0.00, 1),
(5, 'Car',   'Dzire / Etios Sedan (Reference)', '07:00', '12:00', '05h 00m', 0.00, 4800.00, 1),
-- Route 6: Mumbai -> Jaipur
(6, 'Train', 'Jaipur Superfast Express (Sleeper)', '18:50', '12:20 (+1)', '17h 30m', 620.00, 0.00, 1),
(6, 'Bus',   'Western Corridor AC Sleeper', '15:00', '09:30 (+1)', '18h 30m', 1450.00, 0.00, 1),
(6, 'Car',   'Touring Sedan (Reference)', '05:30', '23:30', '18h 00m', 0.00, 15500.00, 1),
-- Route 7: Bengaluru -> Coorg
(7, 'Train', 'Mysuru Rail + Connector', '07:15', '13:30', '06h 15m', 420.00, 0.00, 2),
(7, 'Bus',   'KSRTC Rajahamsa Executive', '08:00', '13:45', '05h 45m', 540.00, 0.00, 1),
(7, 'Car',   'Compact Sedan (Reference)', '06:30', '12:15', '05h 45m', 0.00, 4500.00, 1),
-- Route 8: Mysuru -> Coorg
(8, 'Train', 'Hassan Rail + Local Link', '07:30', '11:00', '03h 30m', 260.00, 0.00, 2),
(8, 'Bus',   'KSRTC Express Bus', '08:30', '11:15', '02h 45m', 220.00, 0.00, 1),
(8, 'Car',   'Hatchback Cab (Reference)', '08:00', '10:45', '02h 45m', 0.00, 2400.00, 1),
-- Route 9: Tirupati -> Coorg
(9, 'Train', 'Tirupati-Mysuru Exp + Bus Link', '19:45', '07:30 (+1)', '11h 45m', 580.00, 0.00, 1),
(9, 'Bus',   'APSRTC / KSRTC Overnight Coach', '20:30', '06:30 (+1)', '10h 00m', 890.00, 0.00, 1),
(9, 'Car',   'Highway MPV (Reference)', '06:00', '15:30', '09h 30m', 0.00, 7900.00, 1),
-- Route 10: Chennai -> Pondicherry
(10, 'Train', 'Puducherry MEMU Express', '06:35', '10:15', '03h 40m', 160.00, 0.00, 1),
(10, 'Bus',   'PRTC ECR AC Deluxe', '07:30', '10:45', '03h 15m', 280.00, 0.00, 1),
(10, 'Car',   'ECR Coastal Sedan (Reference)', '07:00', '10:15', '03h 15m', 0.00, 2900.00, 1),
-- Route 11: Bengaluru -> Pondicherry
(11, 'Train', 'Yesvantpur-Puducherry Exp (Sleeper)', '21:15', '07:00 (+1)', '09h 45m', 380.00, 0.00, 1),
(11, 'Bus',   'KSRTC / SETC Express Sleeper', '22:00', '05:00 (+1)', '07h 00m', 650.00, 0.00, 1),
(11, 'Car',   'Sedan Cab (Reference)', '06:00', '12:30', '06h 30m', 0.00, 5200.00, 1),
-- Route 12: Tirupati -> Pondicherry
(12, 'Train', 'Tirupati-Puducherry Express', '14:20', '20:10', '05h 50m', 240.00, 0.00, 1),
(12, 'Bus',   'APSRTC Ultra Deluxe', '07:30', '12:30', '05h 00m', 390.00, 0.00, 1),
(12, 'Car',   'Sedan Cab (Reference)', '06:30', '11:30', '05h 00m', 0.00, 4200.00, 1),
-- Route 13: Kochi -> Munnar
(13, 'Train', 'Aluva Rail + Hill Shuttle', '07:00', '11:45', '04h 45m', 290.00, 0.00, 2),
(13, 'Bus',   'KSRTC Hill Super Fast', '08:00', '12:00', '04h 00m', 210.00, 0.00, 1),
(13, 'Car',   'Hill Sedan (Reference)', '07:30', '11:30', '04h 00m', 0.00, 3200.00, 1),
-- Route 14: Bengaluru -> Munnar
(14, 'Train', 'Ernakulam Exp + Hill Bus', '20:45', '09:30 (+1)', '12h 45m', 540.00, 0.00, 1),
(14, 'Bus',   'KSRTC Overnight Sleeper', '20:00', '06:00 (+1)', '10h 00m', 920.00, 0.00, 1),
(14, 'Car',   'SUV Hill Tourer (Reference)', '06:00', '15:45', '09h 45m', 0.00, 8200.00, 1),
-- Route 15: Bengaluru -> Ooty
(15, 'Train', 'Mysuru Rail + Nilgiri Bus', '06:15', '13:30', '07h 15m', 430.00, 0.00, 2),
(15, 'Bus',   'KSRTC Airavat Hill Express', '22:30', '05:30 (+1)', '07h 00m', 620.00, 0.00, 1),
(15, 'Car',   'Sedan Cab (Reference)', '06:30', '12:45', '06h 15m', 0.00, 4900.00, 1),
-- Route 16: Chennai -> Ooty
(16, 'Train', 'Nilgiri Blue Mountain Exp (Sleeper)', '21:05', '08:45 (+1)', '11h 40m', 460.00, 0.00, 1),
(16, 'Bus',   'SETC AC Sleeper', '20:00', '06:30 (+1)', '10h 30m', 850.00, 0.00, 1),
(16, 'Car',   'MPV Hill Cab (Reference)', '06:00', '16:15', '10h 15m', 0.00, 8600.00, 1),
-- Route 17: Tirupati -> Ooty
(17, 'Train', 'Coimbatore Exp + Toy Train Link', '20:10', '07:45 (+1)', '11h 35m', 490.00, 0.00, 1),
(17, 'Bus',   'APSRTC / TNSTC Express', '19:30', '05:15 (+1)', '09h 45m', 740.00, 0.00, 1),
(17, 'Car',   'Sedan Cab (Reference)', '06:00', '14:45', '08h 45m', 0.00, 7400.00, 1);

-- Hotels (6 per destination: top 3 by priority=1..3 are defaults; 4..6 provide cheaper & premium options)
INSERT INTO hotels (destination_id, hotel_name, category, price_per_night, persons_per_room, rating, location, facilities, contact, priority, latitude, longitude, image) VALUES
-- Goa (dest 1)
(1, 'Palm Grove Heritage Stay', 'Boutique Budget', 2200.00, 2, 4.4, 'Calangute, North Goa', 'Wi-Fi, Breakfast, Courtyard Garden, AC', '+91-832-2276101', 1, 15.543892, 73.755303, '/static/images/hotels/hotel_1.jpg'),
(1, 'Calangute Courtyard Inn', 'Mid-Range', 2900.00, 2, 4.5, 'Candolim Road, Goa', 'Wi-Fi, Pool, Breakfast, 24h Desk', '+91-832-2276202', 2, 15.518075, 73.762688, '/static/images/hotels/hotel_2.jpg'),
(1, 'Baga Backpacker Dorms', 'Hostel / Economy', 1100.00, 4, 4.1, 'Baga Creek Lane, Goa', 'Wi-Fi, Lockers, Common Lounge, Fan/AC', '+91-832-2276303', 3, 15.555279, 73.751731, '/static/images/hotels/hotel_3.jpg'),
(1, 'Anjuna Coconut Cottages', 'Budget Cottage', 1650.00, 2, 4.2, 'Anjuna, North Goa', 'Wi-Fi, Garden Patio, Scooter Parking', '+91-832-2276404', 4, 15.573594, 73.740746, '/static/images/hotels/hotel_4.jpg'),
(1, 'Fontainhas Townhouse', 'Heritage Boutique', 3800.00, 2, 4.7, 'Panjim Latin Quarter, Goa', 'Wi-Fi, Heritage Balcony, Breakfast', '+91-832-2276505', 5, 15.498889, 73.829444, '/static/images/hotels/hotel_7.jpg'),
(1, 'Miramar Sea Breeze Resort', 'Comfort Resort', 5400.00, 2, 4.8, 'Miramar Beach, Panjim', 'Wi-Fi, Pool, Sea View, Restaurant', '+91-832-2276606', 6, 15.482046, 73.807784, '/static/images/hotels/hotel_9.jpg'),

-- Jaipur (dest 2)
(2, 'Hawa Mahal Haveli Inn', 'Heritage Budget', 1800.00, 2, 4.4, 'Badi Chaupar, Old City', 'Wi-Fi, Rooftop Terrace, AC, Breakfast', '+91-141-2361101', 1, 26.923936, 75.826744, '/static/images/hotels/hotel_5.jpg'),
(2, 'Bani Park Courtyard', 'Mid-Range', 2500.00, 2, 4.5, 'Bani Park, Jaipur', 'Wi-Fi, Garden Dining, Parking, AC', '+91-141-2361202', 2, 26.927722, 75.792465, '/static/images/hotels/hotel_8.jpg'),
(2, 'M.I. Road Traveller Bunk', 'Hostel / Economy', 950.00, 4, 4.2, 'M.I. Road, Central Jaipur', 'Wi-Fi, Shared Lounge, Metro Access', '+91-141-2361303', 3, 26.915458, 75.805603, '/static/images/hotels/hotel_3.jpg'),
(2, 'Sindhi Camp Guest House', 'Economy', 1350.00, 2, 4.0, 'Station Road, Jaipur', 'Wi-Fi, Hot Water, Travel Desk', '+91-141-2361404', 4, 26.920612, 75.787822, '/static/images/hotels/hotel_7.jpg'),
(2, 'Amer Road Heritage Suites', 'Heritage Boutique', 3900.00, 2, 4.7, 'Amer Road, Jaipur', 'Wi-Fi, Courtyard Pool, Breakfast', '+91-141-2361505', 5, 26.953543, 75.840492, '/static/images/hotels/hotel_1.jpg'),

-- Coorg (dest 3)
(3, 'Madikeri Mist Homestay', 'Budget Homestay', 1750.00, 2, 4.5, 'Stuart Hill, Madikeri', 'Wi-Fi, Estate Coffee, Home Breakfast', '+91-8272-221101', 1, 12.421520, 75.736410, '/static/images/hotels/hotel_6.jpg'),
(3, 'Kushalnagar Estate Cottages', 'Mid-Range', 2600.00, 2, 4.4, 'Kushalnagar Road, Coorg', 'Wi-Fi, Bonfire Lawn, Parking', '+91-8272-221202', 2, 12.456210, 75.862340, '/static/images/hotels/hotel_8.jpg'),
(3, 'Raja Seat Traveller Lodge', 'Economy Lodge', 1150.00, 4, 4.1, 'Town Centre, Madikeri', 'Wi-Fi, Family Quad Room, Hot Water', '+91-8272-221303', 3, 12.416700, 75.735100, '/static/images/hotels/hotel_3.jpg'),
(3, 'Abbey Road Coffee Cabin', 'Budget Cottage', 1450.00, 2, 4.3, 'Abbey Falls Road, Coorg', 'Wi-Fi, Verandah, Plantation Walk', '+91-8272-221404', 4, 12.444920, 75.724810, '/static/images/hotels/hotel_4.jpg'),
(3, 'Silver Oak Valley Retreat', 'Comfort Resort', 4200.00, 2, 4.7, 'Makkandur, Coorg', 'Wi-Fi, Valley View, Breakfast', '+91-8272-221505', 5, 12.463110, 75.713420, '/static/images/hotels/hotel_9.jpg'),

-- Pondicherry (dest 4)
(4, 'White Town Verandah', 'Boutique Budget', 2100.00, 2, 4.5, 'Rue Suffren, White Town', 'Wi-Fi, AC, Cycle Rentals, Courtyard', '+91-413-2221101', 1, 11.933812, 79.834210, '/static/images/hotels/hotel_7.jpg'),
(4, 'Promenade Bay Residency', 'Mid-Range', 2800.00, 2, 4.4, 'Mission Street, Pondicherry', 'Wi-Fi, Breakfast, AC, Elevator', '+91-413-2221202', 2, 11.936781, 79.830115, '/static/images/hotels/hotel_8.jpg'),
(4, 'Heritage Quarter Hostel', 'Hostel / Economy', 1000.00, 4, 4.2, 'Bussy Street, Pondicherry', 'Wi-Fi, Terrace Kitchen, Lockers', '+91-413-2221303', 3, 11.929640, 79.828940, '/static/images/hotels/hotel_3.jpg'),
(4, 'Serenity Beach Guest House', 'Budget Stay', 1500.00, 2, 4.1, 'Kottakuppam, Pondicherry', 'Wi-Fi, Beach Walk, Parking', '+91-413-2221404', 4, 11.970140, 79.844210, '/static/images/hotels/hotel_4.jpg'),
(4, 'Villa Montclair Heritage', 'Heritage Boutique', 4100.00, 2, 4.8, 'Rue Romain Rolland, White Town', 'Wi-Fi, Colonial Pool, Breakfast', '+91-413-2221505', 5, 11.931520, 79.835120, '/static/images/hotels/hotel_9.jpg'),

-- Munnar (dest 5)
(5, 'Tea Valley Homestay', 'Budget Homestay', 1650.00, 2, 4.5, 'Chithirapuram, Munnar', 'Wi-Fi, Tea Estate View, Hot Water', '+91-4865-231101', 1, 10.056310, 77.043120, '/static/images/hotels/hotel_6.jpg'),
(5, 'High Range Mist Inn', 'Mid-Range', 2400.00, 2, 4.4, 'Old Munnar Town', 'Wi-Fi, Breakfast, Travel Desk', '+91-4865-231202', 2, 10.089120, 77.061540, '/static/images/hotels/hotel_8.jpg'),
(5, 'Devikulam Backpacker Lodge', 'Economy Lodge', 1050.00, 4, 4.1, 'Devikulam Road, Munnar', 'Wi-Fi, Quad Room, Parking', '+91-4865-231303', 3, 10.062340, 77.101230, '/static/images/hotels/hotel_3.jpg'),
(5, 'Pallivasal Cardamom Cottages', 'Budget Cottage', 1400.00, 2, 4.2, 'Pallivasal, Munnar', 'Wi-Fi, Spice Garden, Breakfast', '+91-4865-231404', 4, 10.054210, 77.067890, '/static/images/hotels/hotel_4.jpg'),
(5, 'Shola Cloud Resort', 'Comfort Resort', 4000.00, 2, 4.7, 'Pothamedu Viewpoint, Munnar', 'Wi-Fi, Balcony, Restaurant', '+91-4865-231505', 5, 10.066510, 77.045120, '/static/images/hotels/hotel_2.jpg'),

-- Ooty (dest 6)
(6, 'Nilgiri Heritage Cottage', 'Boutique Budget', 1750.00, 2, 4.4, 'Charring Cross, Ooty', 'Wi-Fi, Heater, Garden Lawn', '+91-423-2441101', 1, 11.412540, 76.706120, '/static/images/hotels/hotel_6.jpg'),
(6, 'Botanical Ridge Hotel', 'Mid-Range', 2450.00, 2, 4.5, 'Udhagamandalam East, Ooty', 'Wi-Fi, Breakfast, Parking', '+91-423-2441202', 2, 11.418810, 76.711450, '/static/images/hotels/hotel_8.jpg'),
(6, 'Ooty Lake Traveller Bunk', 'Economy Lodge', 980.00, 4, 4.1, 'Lake Road, Ooty', 'Wi-Fi, Quad Dorm, Hot Water', '+91-423-2441303', 3, 11.404120, 76.688910, '/static/images/hotels/hotel_3.jpg'),
(6, 'Coonoor Road Pine Inn', 'Economy', 1380.00, 2, 4.2, 'Coonoor Road, Ooty', 'Wi-Fi, Tea Bar, Heater', '+91-423-2441404', 4, 11.401820, 76.713420, '/static/images/hotels/hotel_7.jpg'),
(6, 'Fern Hill Colonial Manor', 'Heritage Boutique', 4100.00, 2, 4.7, 'Fern Hill, Ooty', 'Wi-Fi, Fireplace Lounge, Breakfast', '+91-423-2441505', 5, 11.396520, 76.687310, '/static/images/hotels/hotel_9.jpg');

-- Restaurants (5 per destination: price_per_person = daily estimated meal cost per person in INR)
INSERT INTO restaurants (destination_id, restaurant_name, cuisine, meal_type, price_per_person, rating, location, priority, latitude, longitude, image) VALUES
-- Goa (dest 1)
(1, 'Kokum Coastal Kitchen', 'Goan & Konkani', 'Breakfast, Lunch & Dinner', 450.00, 4.5, 'Calangute Circle, Goa', 1, 15.544910, 73.758120, '/static/images/restaurants/food_1.jpg'),
(1, 'Panjim Spice Thali House', 'South Indian & Goan Thali', 'Full Day Meals', 320.00, 4.4, 'MG Road, Panjim', 2, 15.497120, 73.825310, '/static/images/restaurants/food_2.jpg'),
(1, 'Chapora Cliff Cafe', 'Continental & Seafood', 'Cafe & Dinner', 600.00, 4.6, 'Chapora Lane, Goa', 3, 15.605420, 73.738120, '/static/images/restaurants/food_3.jpg'),
(1, 'Mapusa Local Tiffin & Meals', 'Homestyle Vegetarian & Fish', 'Budget Thali Plan', 240.00, 4.2, 'Mapusa Market, Goa', 4, 15.591420, 73.808710, '/static/images/restaurants/food_4.jpg'),
(1, 'Fontainhas Heritage Bistro', 'Indo-Portuguese', 'Fine Casual', 850.00, 4.7, 'Fontainhas, Panjim', 5, 15.498120, 73.830420, '/static/images/restaurants/food_5.jpg'),

-- Jaipur (dest 2)
(2, 'Johari Courtyard Thali', 'Rajasthani Vegetarian', 'Full Day Thali Plan', 360.00, 4.6, 'Johari Bazaar, Jaipur', 1, 26.918820, 75.826120, '/static/images/restaurants/food_6.jpg'),
(2, 'Bapu Bazaar Kachori & Meals', 'North Indian Street & Meals', 'Budget All-Day', 250.00, 4.3, 'Bapu Bazaar, Jaipur', 2, 26.919540, 75.822410, '/static/images/restaurants/food_7.jpg'),
(2, 'Amber View Terrace', 'Mughlai & Rajasthani', 'Lunch & Dinner', 580.00, 4.5, 'Amer Road, Jaipur', 3, 26.958120, 75.842310, '/static/images/restaurants/food_8.jpg'),
(2, 'Sindhi Camp Annapurna', 'Homestyle Vegetarian', 'Economy Meals', 200.00, 4.1, 'Station Road, Jaipur', 4, 26.921210, 75.788120, '/static/images/restaurants/food_9.jpg'),
(2, 'Civil Lines Heritage Kitchen', 'Royal Rajasthani', 'Fine Casual', 820.00, 4.7, 'Civil Lines, Jaipur', 5, 26.906310, 75.781230, '/static/images/restaurants/food_2.jpg'),

-- Coorg (dest 3)
(3, 'Kodava Spice Kitchen', 'Coorg Traditional', 'Breakfast, Lunch & Dinner', 400.00, 4.6, 'Madikeri Main Road', 1, 12.421120, 75.738120, '/static/images/restaurants/food_10.jpg'),
(3, 'Malnad Vegetarian Mess', 'Karnataka & South Indian', 'Full Day Meals', 260.00, 4.3, 'College Road, Madikeri', 2, 12.423410, 75.736120, '/static/images/restaurants/food_2.jpg'),
(3, 'Coffee Blossom Bistro', 'Cafe & Local Plates', 'Brunch & Dinner', 520.00, 4.5, 'Raja Seat Road, Coorg', 3, 12.417810, 75.734120, '/static/images/restaurants/food_3.jpg'),
(3, 'Kushalnagar Tiffin Centre', 'South Indian Tiffin', 'Budget Meals', 190.00, 4.1, 'Bus Stand Road, Coorg', 4, 12.456910, 75.860120, '/static/images/restaurants/food_4.jpg'),
(3, 'Estate Verandah Dining', 'Kodava & Grill', 'Fine Casual', 760.00, 4.7, 'Stuart Hill, Coorg', 5, 12.420120, 75.734910, '/static/images/restaurants/food_8.jpg'),

-- Pondicherry (dest 4)
(4, 'Rue Suffren Courtyard Cafe', 'Franco-Tamil', 'All-Day Dining', 460.00, 4.6, 'White Town, Pondicherry', 1, 11.933120, 79.834510, '/static/images/restaurants/food_12.jpg'),
(4, 'Saravana Tamil Mess', 'South Indian Vegetarian', 'Budget Thali Plan', 240.00, 4.4, 'Anna Salai, Pondicherry', 2, 11.935420, 79.826120, '/static/images/restaurants/food_2.jpg'),
(4, 'Promenade Bay Creperie', 'French Bakery & Seafood', 'Cafe & Dinner', 590.00, 4.5, 'Beach Road, Pondicherry', 3, 11.931920, 79.835910, '/static/images/restaurants/food_3.jpg'),
(4, 'Mission Street Tiffin Corner', 'Tamil Tiffin & Meals', 'Economy Meals', 195.00, 4.2, 'Mission Street, Pondicherry', 4, 11.936120, 79.831210, '/static/images/restaurants/food_4.jpg'),
(4, 'La Villa Terrace Dining', 'Mediterranean & French', 'Fine Casual', 880.00, 4.8, 'Rue Surcouf, White Town', 5, 11.930120, 79.834210, '/static/images/restaurants/food_5.jpg'),

-- Munnar (dest 5)
(5, 'Malabar Spice Bhojanalaya', 'Kerala Sadya & Curry', 'Full Day Meals', 340.00, 4.5, 'Old Munnar Bazaar', 1, 10.088410, 77.060120, '/static/images/restaurants/food_11.jpg'),
(5, 'High Range Tea House', 'Kerala & North Indian', 'Breakfast & Dinner', 420.00, 4.4, 'GH Road, Munnar', 2, 10.086120, 77.062340, '/static/images/restaurants/food_12.jpg'),
(5, 'Cardamom Mist Cafe', 'Continental & Bakery', 'Cafe & Lunch', 510.00, 4.5, 'Chithirapuram, Munnar', 3, 10.058120, 77.044510, '/static/images/restaurants/food_3.jpg'),
(5, 'Munnar Town Appam Corner', 'Homestyle Kerala', 'Budget Meals', 210.00, 4.2, 'Market Road, Munnar', 4, 10.090120, 77.058910, '/static/images/restaurants/food_4.jpg'),
(5, 'Shola Ridge Kitchen', 'Malabar Heritage', 'Fine Casual', 740.00, 4.7, 'Pothamedu, Munnar', 5, 10.067120, 77.046120, '/static/images/restaurants/food_1.jpg'),

-- Ooty (dest 6)
(6, 'Nilgiri Garden Kitchen', 'South Indian & Nilgiri', 'Full Day Meals', 350.00, 4.4, 'Commercial Road, Ooty', 1, 11.411210, 76.701450, '/static/images/restaurants/food_10.jpg'),
(6, 'Charring Cross Bhavan', 'Tamil Vegetarian', 'Budget Meals', 230.00, 4.3, 'Charring Cross, Ooty', 2, 11.412910, 76.705910, '/static/images/restaurants/food_2.jpg'),
(6, 'Toda Valley Cafe & Bakehouse', 'Cafe & Continental', 'Brunch & Dinner', 490.00, 4.6, 'Elk Hill Road, Ooty', 3, 11.407120, 76.708120, '/static/images/restaurants/food_3.jpg'),
(6, 'Lake View Tiffin Stall', 'Economy South Indian', 'Economy Meals', 190.00, 4.1, 'Ooty Lake Road', 4, 11.404810, 76.689410, '/static/images/restaurants/food_4.jpg'),
(6, 'Fern Hill Colonial Dining', 'Anglo-Indian & South', 'Fine Casual', 780.00, 4.7, 'Fern Hill, Ooty', 5, 11.397120, 76.688120, '/static/images/restaurants/food_8.jpg');

-- Tourist Places (6 per destination: top 3 by priority=1..3 are defaults)
INSERT INTO tourist_places (destination_id, place_name, category, entry_fee, visit_duration, rating, location, priority, latitude, longitude, image, description) VALUES
-- Goa (dest 1)
(1, 'Fort Aguada & Lighthouse', 'Heritage Fort', 50.00, '2 hrs', 4.6, 'Sinquerim, North Goa', 1, 15.492030, 73.773730, '/static/images/places/place_1.jpg', '17th-century Portuguese sea fort overlooking the Arabian Sea and Mandovi estuary.'),
(1, 'Baga & Calangute Coastline', 'Beach & Promenade', 0.00, '2.5 hrs', 4.4, 'Calangute, North Goa', 2, 15.555279, 73.751731, '/static/images/places/place_2.jpg', 'Golden sandy shoreline ideal for sunrise walks and sunset coastal views.'),
(1, 'Basilica of Bom Jesus', 'UNESCO Heritage', 40.00, '1.5 hrs', 4.8, 'Old Goa', 3, 15.500877, 73.911625, '/static/images/places/place_3.jpg', 'Iconic baroque church in Old Goa celebrated for its laterite facade and history.'),
(1, 'Dudhsagar Forest Sanctuary Entry', 'Waterfall & Nature', 400.00, '4 hrs', 4.7, 'Mollem, South Goa', 4, 15.314412, 74.314312, '/static/images/places/place_4.jpg', 'Four-tiered forest waterfall nestled inside Bhagwan Mahaveer Sanctuary.'),
(1, 'Chapora Fort Viewpoint', 'Fort & Panorama', 0.00, '1.5 hrs', 4.5, 'Vagator, North Goa', 5, 15.606190, 73.736420, '/static/images/places/place_5.jpg', 'Cliffside laterite fort offering sweeping views over Vagator Beach and Chapora river.'),
(1, 'Goa State Museum', 'Museum & Culture', 30.00, '1.5 hrs', 4.3, 'Panjim, Goa', 6, 15.494510, 73.835120, '/static/images/places/place_6.jpg', 'Curated galleries showcasing Goan sculpture, manuscripts, and maritime heritage.'),

-- Jaipur (dest 2)
(2, 'Amber Fort & Palace', 'Heritage Fort', 100.00, '3 hrs', 4.8, 'Amer, Jaipur', 1, 26.985487, 75.851345, '/static/images/places/place_7.jpg', 'Hilltop Rajputana fortress featuring Sheesh Mahal, cobbled courtyards, and Maota Lake views.'),
(2, 'Hawa Mahal Facade & Museum', 'Palace Landmark', 50.00, '1.5 hrs', 4.7, 'Badi Chaupar, Jaipur', 2, 26.923936, 75.826744, '/static/images/places/place_8.jpg', 'Five-storey honeycomb sandstone facade designed with 953 ventilated jharokha windows.'),
(2, 'Jantar Mantar Observatory', 'UNESCO Heritage', 50.00, '1.5 hrs', 4.6, 'Pink City, Jaipur', 3, 26.924762, 75.824560, '/static/images/places/place_9.jpg', '18th-century stone astronomical instruments including the world''s largest stone sundial.'),
(2, 'Nahargarh Fort Sunset Ridge', 'Hill Fort', 50.00, '2 hrs', 4.6, 'Aravalli Ridge, Jaipur', 4, 26.937297, 75.815482, '/static/images/places/place_10.jpg', 'Aravalli escarpment fort overlooking the entire Pink City skyline.'),
(2, 'City Palace Courtyard', 'Royal Museum', 300.00, '2.5 hrs', 4.7, 'Jaleb Chowk, Jaipur', 5, 26.925771, 75.823659, '/static/images/places/place_11.jpg', 'Palatial complex blending Rajput and Mughal architecture with textile galleries.'),
(2, 'Jal Mahal Promenade', 'Lakefront View', 0.00, '1 hr', 4.4, 'Man Sagar Lake, Jaipur', 6, 26.953463, 75.846191, '/static/images/places/place_12.jpg', 'Tranquil lakeside walkway viewing the symmetric water palace across Man Sagar Lake.'),

-- Coorg (dest 3)
(3, 'Abbey Falls Forest Walk', 'Waterfall', 30.00, '1.5 hrs', 4.5, 'Hebbettageri, Coorg', 1, 12.458120, 75.716810, '/static/images/places/place_13.jpg', 'Roaring cascade framed by coffee bushes, pepper vines, and a hanging bridge.'),
(3, 'Raja''s Seat Garden', 'Viewpoint & Park', 20.00, '1.5 hrs', 4.6, 'Stuart Hill, Madikeri', 2, 12.415120, 75.733610, '/static/images/places/place_14.jpg', 'Terraced hillside garden looking out across layered Western Ghats valleys.'),
(3, 'Dubare Elephant Camp Ferry', 'River & Nature', 100.00, '2.5 hrs', 4.5, 'Kushalnagar, Coorg', 3, 12.371210, 75.904120, '/static/images/places/place_15.jpg', 'Riverbank forestry camp along the Kaveri offering guided river walks and trails.'),
(3, 'Talacauvery Origin Temple', 'Hill Sanctuary', 0.00, '2 hrs', 4.7, 'Brahmagiri Hills, Coorg', 4, 12.385120, 75.490120, '/static/images/places/place_16.jpg', 'Sacred headwaters of the Kaveri river perched high on the Brahmagiri slopes.'),
(3, 'Namdroling Golden Monastery', 'Cultural Landmark', 0.00, '1.5 hrs', 4.7, 'Bylakuppe, Coorg', 5, 12.431210, 75.966910, '/static/images/places/place_17.jpg', 'Peaceful Tibetan Buddhist monastery known for painted halls and prayer gardens.'),
(3, 'Mandalpatti Jeep Ridge', 'Mountain Ridge', 250.00, '3 hrs', 4.6, 'Pushpagiri Foothills', 6, 12.548910, 75.702120, '/static/images/places/place_18.jpg', 'High-altitude windswept meadow overlooking misty shola valleys.'),

-- Pondicherry (dest 4)
(4, 'Promenade & Rock Beach', 'Coastal Walk', 0.00, '2 hrs', 4.7, 'Goubert Avenue, Pondicherry', 1, 11.931790, 79.836410, '/static/images/places/place_19.jpg', 'Vehicle-free seafront boulevard lined with heritage landmarks and Bay of Bengal waves.'),
(4, 'Auroville Matrimandir Viewpoint', 'Cultural & Park', 0.00, '2.5 hrs', 4.6, 'Auroville, Puducherry', 2, 12.006910, 79.810420, '/static/images/places/place_20.jpg', 'Leafy experimental township paths leading to the golden dome viewing lawn.'),
(4, 'Pondicherry Museum & Park', 'Museum & Heritage', 20.00, '1.5 hrs', 4.3, 'Bharathi Park, White Town', 3, 11.933810, 79.834910, '/static/images/places/place_21.jpg', 'Arikamedu Roman trade artifacts, Chola bronzes, and French colonial collections.'),
(4, 'Paradise Beach Boat Ferry', 'Island Beach', 300.00, '3 hrs', 4.5, 'Chunnambar Backwaters', 4, 11.883210, 79.819120, '/static/images/places/place_22.jpg', 'Short backwater ferry crossing to a quiet sandbar beach lined with casuarina trees.'),
(4, 'French Quarter Heritage Walk', 'Architecture', 0.00, '1.5 hrs', 4.7, 'Rue Romain Rolland', 5, 11.930120, 79.834210, '/static/images/places/place_23.jpg', 'Self-guided stroll past ochre villas, bougainvillea walls, and quiet cafes.'),
(4, 'Botanical Garden', 'Garden', 20.00, '1.5 hrs', 4.2, 'Maraimalai Adigal Salai', 6, 11.929610, 79.821120, '/static/images/places/place_24.jpg', 'Historic 1826 botanical park featuring rare tropical trees and shaded avenues.'),

-- Munnar (dest 5)
(5, 'Eravikulam National Park', 'Wildlife & Tea Hills', 200.00, '3 hrs', 4.8, 'Rajamalai, Munnar', 1, 10.197210, 77.058120, '/static/images/places/place_25.jpg', 'Rolling shola-grassland sanctuary home to the Nilgiri tahr and panoramic tea ridges.'),
(5, 'KDHP Tea Museum', 'Heritage Museum', 120.00, '1.5 hrs', 4.4, 'Nallathanni Estate, Munnar', 2, 10.097810, 77.052120, '/static/images/places/place_26.jpg', 'Century-old tea estate exhibit explaining orthodox tea processing and Nilgiri history.'),
(5, 'Mattupetty Dam & Echo Point', 'Lake & Viewpoint', 20.00, '2 hrs', 4.5, 'Mattupetty, Munnar', 3, 10.106120, 77.123810, '/static/images/places/place_27.jpg', 'Calm mountain reservoir surrounded by eucalyptus groves and green hills.'),
(5, 'Top Station Viewpoint', 'Mountain Panorama', 0.00, '2 hrs', 4.7, 'Kanthalloor Road, Munnar', 4, 10.125810, 77.245120, '/static/images/places/place_28.jpg', 'Highest border ridge offering morning cloud-sea vistas over Tamil Nadu valleys.'),
(5, 'Rose & Blossom Hydel Park', 'Botanical Park', 40.00, '1.5 hrs', 4.3, 'Aluva Road, Munnar', 5, 10.075120, 77.064120, '/static/images/places/place_29.jpg', 'Riverside terraced gardens with seasonal blooms and shaded walkways.'),
(5, 'Attukad Waterfall Bridge', 'Waterfall', 0.00, '1.5 hrs', 4.5, 'Pallivasal, Munnar', 6, 10.036120, 77.041920, '/static/images/places/place_30.jpg', 'Scenic valley bridge looking onto cascading mountain falls through spice forests.'),

-- Ooty (dest 6)
(6, 'Government Botanical Garden', 'Botanical Garden', 50.00, '2 hrs', 4.6, 'Vannarapettai, Ooty', 1, 11.419120, 76.711810, '/static/images/places/place_31.jpg', '55-acre tiered Victorian botanical park with fossilized tree trunks and fern houses.'),
(6, 'Doddabetta Peak Observatory', 'Mountain Peak', 20.00, '1.5 hrs', 4.5, 'Doddabetta Road, Ooty', 2, 11.400810, 76.735120, '/static/images/places/place_32.jpg', 'Highest peak in the Nilgiris at 2,637 metres with sweeping cloud-forest views.'),
(6, 'Ooty Lake & Boat House', 'Lake & Promenade', 30.00, '2 hrs', 4.3, 'Lake Road, Ooty', 3, 11.403910, 76.688120, '/static/images/places/place_33.jpg', 'Eucalyptus-fringed artificial lake offering quiet lakeside paths and pedal boats.'),
(6, 'Government Rose Garden', 'Flower Terrace', 40.00, '1.5 hrs', 4.5, 'Elk Hill Slopes, Ooty', 4, 11.405210, 76.709120, '/static/images/places/place_34.jpg', 'Curved hillside terraces cultivating thousands of heritage rose varieties.'),
(6, 'Pine Forest & Pykara Road', 'Forest & Meadow', 20.00, '1.5 hrs', 4.4, 'Thalaikundha, Ooty', 5, 11.441210, 76.641210, '/static/images/places/place_35.jpg', 'Tall pine canopy along gentle slopes leading toward Pykara waterfalls.'),
(6, 'Tea Factory & Chocolate Museum', 'Factory Tour', 30.00, '1 hr', 4.2, 'Doddabetta Junction, Ooty', 6, 11.409120, 76.721910, '/static/images/places/place_36.jpg', 'Working Nilgiri tea processing floor with tasting counter.');

-- Local Transport Options (3 per destination)
INSERT INTO local_transport (destination_id, transport_type, minimum_fare, per_km_charge, priority) VALUES
-- Goa
(1, 'Auto Rickshaw / Local Taxi', 50.00, 20.00, 1),
(1, 'Kadamba Public Bus Pass', 40.00, 8.00, 2),
(1, 'Rented Two-Wheeler (Ref. Fuel)', 80.00, 12.00, 3),
-- Jaipur
(2, 'Auto Rickshaw & E-Rickshaw', 40.00, 15.00, 1),
(2, 'Jaipur Metro & JCTSL Bus', 30.00, 6.00, 2),
(2, 'Point-to-Point Local Cab', 80.00, 18.00, 3),
-- Coorg
(3, 'Local Auto / Town Jeep', 50.00, 22.00, 1),
(3, 'KSRTC Town & Estate Bus', 35.00, 7.00, 2),
(3, 'Sightseeing Cab (Daily Ref.)', 120.00, 24.00, 3),
-- Pondicherry
(4, 'Auto Rickshaw / Bicycle', 40.00, 16.00, 1),
(4, 'PRTC Town Shuttle', 25.00, 6.00, 2),
(4, 'Scooter Rental (Ref. Fuel)', 75.00, 10.00, 3),
-- Munnar
(5, 'Local Auto Rickshaw', 50.00, 20.00, 1),
(5, 'KSRTC Hill Shuttle', 35.00, 8.00, 2),
(5, 'Hill Jeep Sightseeing', 140.00, 26.00, 3),
-- Ooty
(6, 'Auto Rickshaw', 45.00, 18.00, 1),
(6, 'TNSTC Nilgiri Town Bus', 30.00, 7.00, 2),
(6, 'Local Sightseeing Cab', 110.00, 22.00, 3);
