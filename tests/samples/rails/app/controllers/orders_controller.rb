class OrdersController < ApplicationController
  before_action :require_user
  before_action :load_order, only: %i[show destroy]

  # 新しい順に注文を並べる
  def index
    @orders = Order.recent(limit: 20)
  end

  def show; end

  def create
    order = PlaceOrder.new(current_user).call(order_params)
    redirect_to order_path(order)
  rescue ActiveRecord::RecordInvalid => error
    render :index, alert: describe(error)
  end

  def destroy
    @order.cancel!
    redirect_to orders_path
  end

  private

  def load_order
    @order = Order.find(params[:id])
  end

  def order_params
    params.require(:order).permit(:sku, :price)
  end

  def describe(error)
    "保存できません: #{format_error(error)}"
  end

  def format_error(error) = error.message.strip
end
