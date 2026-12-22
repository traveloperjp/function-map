package shop

trait Priced {
  def price: Int
  def label: String = s"${formatPrice(price)}"
  protected def formatPrice(price: Int): String = s"$price円"
}

final case class Order(items: List[Int]) extends Priced {
  override def price: Int = items.map(Order.applyTax).sum
}

object Order {
  def applyTax(price: Int): Int = price * 110 / 100

  def parseOrder(text: String): Either[String, Order] =
    text.split(",").toList match {
      case Nil => Left("空")
      case parts => Right(Order(parts.map(parsePrice)))
    }

  private def parsePrice(text: String): Int = text.trim.toInt
}
