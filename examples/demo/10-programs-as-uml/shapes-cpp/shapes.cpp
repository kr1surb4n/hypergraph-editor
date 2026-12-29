#include "shapes.hpp"

#include <utility>

Shape::Shape(std::string name) : name_(std::move(name)) {}
const std::string& Shape::name() const { return name_; }

Circle::Circle(double radius) : Shape("circle"), radius_(radius) {}
double Circle::area() const { return 3.14159265 * radius_ * radius_; }

Box::Box(double width, double height) : Shape("box"), width_(width), height_(height) {}
double Box::area() const { return width_ * height_; }

void Drawing::add(std::unique_ptr<Shape> shape) { shapes_.push_back(std::move(shape)); }

double Drawing::covered() const {
    double sum = 0;
    for (const auto& shape : shapes_) {
        sum += shape->area();
    }
    return sum;
}
