local Order = {}
Order.__index = Order

function Order.new(name)
  local self = setmetatable({}, Order)
  self.name = name
  self:reset_items()
  return self
end

function Order:reset_items()
  self.items = {}
end

local function apply_tax(price)
  return price * 1.1
end

Order.total = function(self)
  local sum = 0
  for _, price in ipairs(self.items) do
    sum = sum + apply_tax(price)
  end
  return sum
end

return Order
