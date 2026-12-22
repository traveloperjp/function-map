class PlaceOrder
  def initialize(user)
    @user = user
  end

  def call(attributes)
    Order.transaction do
      order = @user.orders.create!(attributes)
      order.recalculate
      order.save!
      order
    end
  end
end
