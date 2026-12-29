#include <iostream>

#include "shapes.hpp"

int main() {
    Drawing drawing;
    drawing.add(std::make_unique<Circle>(2));
    drawing.add(std::make_unique<Box>(3, 4));
    std::cout << "covered: " << drawing.covered() << "\n";
    return 0;
}
