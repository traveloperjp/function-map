using Microsoft.AspNetCore.Mvc;

namespace Shop.Api
{
    [ApiController]
    [Route("api/orders")]
    public class OrdersController : ControllerBase
    {
        private readonly IOrderService _service;

        public OrdersController(IOrderService service)
        {
            _service = service;
        }

        [HttpGet("{id}")]
        public async Task<ActionResult<Order>> Show(int id)
        {
            var order = await _service.FindOrderAsync(id);
            return order is null ? NotFound() : Ok(ToView(order));
        }

        [HttpPost]
        public Task<Order> Create([FromBody] OrderInput input) => _service.PlaceOrderAsync(input);

        private static OrderView ToView(Order order) =>
            new OrderView(order.Id, order.CalculateTotal());
    }

    public interface IOrderService
    {
        Task<Order?> FindOrderAsync(int id);
        Task<Order> PlaceOrderAsync(OrderInput input);
    }

    public class OrderService : IOrderService
    {
        private readonly Dictionary<int, Order> _orders = new();

        public Task<Order?> FindOrderAsync(int id)
        {
            return Task.FromResult(_orders.GetValueOrDefault(id));
        }

        public async Task<Order> PlaceOrderAsync(OrderInput input)
        {
            Validate(input);
            var order = new Order(input.Prices);
            _orders[order.Id] = order;
            await NotifyShopAsync(order);
            return order;
        }

        private void Validate(OrderInput input)
        {
            if (input.Prices.Count == 0)
            {
                throw new ArgumentException("空の注文 {");
            }
        }

        private Task NotifyShopAsync(Order order) => Task.CompletedTask;
    }

    public class Order
    {
        public Order(List<int> prices)
        {
            Prices = prices;
        }

        public int Id { get; set; }
        public List<int> Prices { get; }

        public int CalculateTotal()
        {
            foreach (var price in Prices) { }
            return Prices.Sum() + Shipping();
        }

        static int Shipping() { return 300; }
    }

    public record OrderInput(List<int> Prices);
    public record OrderView(int Id, int Total);
}
