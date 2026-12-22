defmodule ShopWeb.OrderController do
  use ShopWeb, :controller
  alias Shop.Orders

  plug :require_user when action in [:create]

  def index(conn, _params) do
    render(conn, :index, orders: Orders.list_orders())
  end

  def create(conn, %{"order" => params}) do
    with {:ok, order} <- Orders.place_order(params) do
      redirect(conn, to: ~p"/orders/#{order}")
    end
  end

  defp require_user(conn, _options), do: conn
end

defmodule Shop.Orders do
  @doc "すべての注文を返す"
  def list_orders, do: Shop.Repo.all(Order)

  def place_order(params) do
    params
    |> build_changeset()
    |> Shop.Repo.insert()
    |> notify_shop()
  end

  defp build_changeset(params), do: Map.put(params, :total, sum_prices(params))

  defp sum_prices(%{prices: []}), do: 0
  defp sum_prices(%{prices: prices}), do: Enum.sum(prices)

  defp notify_shop({:ok, order}) do
    {:ok, order}
  end

  defp notify_shop(error), do: error
end
