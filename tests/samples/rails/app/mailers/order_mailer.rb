class OrderMailer < ApplicationMailer
  def placed(order)
    @order = order
    mail to: "shop@example.com", subject: subject_for(order)
  end

  def subject_for(order)
    "注文 #{order.id}"
  end
end
