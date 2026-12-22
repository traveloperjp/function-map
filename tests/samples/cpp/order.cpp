#include "order.h"

namespace shop {

static int apply_tax(int price)
{
    return price * 110 / 100;
}

Order::Order(std::string name) : prices_{} {
    if (name.empty()) {
        report_error("空");
    }
}

int Order::total() const {
    int sum = 0;
    for (const auto& price : prices_) {
        sum += apply_tax(clamp_price(price));
    }
    return sum;
}

void report_error(const char* text) {
    std::puts(text);
}

}  // namespace shop

int main(int argc, char** argv) {
    shop::Order order("本");
    return order.discounted(50) > 0 ? 0 : 1;
}
