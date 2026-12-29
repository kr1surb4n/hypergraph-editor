#pragma once
#include <memory>
#include <string>
#include <vector>

// Something that has an area.
class Shape {
public:
    explicit Shape(std::string name);
    virtual ~Shape() = default;
    virtual double area() const = 0;
    const std::string& name() const;

private:
    std::string name_;
};

class Circle : public Shape {
public:
    explicit Circle(double radius);
    double area() const override;

private:
    double radius_;
};

class Box : public Shape {
public:
    Box(double width, double height);
    double area() const override;

protected:
    double width_;
    double height_;
};

// Holds shapes and adds up what they cover.
class Drawing {
public:
    void add(std::unique_ptr<Shape> shape);
    double covered() const;

private:
    std::vector<std::unique_ptr<Shape>> shapes_;
};
