class Order < ApplicationRecord
  has_many :line_items
  after_create :notify_shop

  scope :recent, ->(limit: 10) { order(created_at: :desc).limit(limit) }

  def self.import(rows)
    rows.map { |row| new(row).tap(&:recalculate) }
  end

  def total
    line_items.sum(&:subtotal) + shipping
  end

  def cancel!
    raise "発送済み" if shipped?

    update!(cancelled_at: Time.current)
  end

  def shipped?
    shipped_at.present?
  end

  def recalculate
    self.price = total
  end

  private

  def shipping
    300
  end

  def notify_shop
    OrderMailer.placed(self).deliver_later
  end
end
