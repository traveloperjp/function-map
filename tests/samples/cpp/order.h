#pragma once
#include <string>
#include <vector>

namespace shop {

class Store;

class Order {
public:
    explicit Order(std::string name);
    int total() const;
    int discounted(int rate) const { return total() * rate / 100; }

private:
    std::vector<int> prices_;
};

template <typename T>
T clamp_price(T price) {
    return price < 0 ? T{0} : price;
}

}  // namespace shop
