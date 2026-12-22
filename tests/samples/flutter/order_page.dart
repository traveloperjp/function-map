import 'package:flutter/material.dart';

void main() => runApp(const ShopApp());

class ShopApp extends StatelessWidget {
  const ShopApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(home: OrderPage(store: OrderStore()));
  }
}

class OrderPage extends StatefulWidget {
  const OrderPage({super.key, required this.store});
  final OrderStore store;

  @override
  State<OrderPage> createState() => _OrderPageState();
}

class _OrderPageState extends State<OrderPage> {
  List<int> _prices = [];

  @override
  void initState() {
    super.initState();
    _reloadOrders();
  }

  Future<void> _reloadOrders() async {
    final prices = await widget.store.fetchPrices();
    setState(() => _prices = prices);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      floatingActionButton: FloatingActionButton(onPressed: _addOrder),
      body: Column(children: [for (final price in _prices) _buildRow(price)]),
    );
  }

  Widget _buildRow(int price) => Text(formatPrice(price));

  void _addOrder() {
    widget.store.addPrice(100);
    _reloadOrders();
  }
}

class OrderStore {
  final _prices = <int>[];

  Future<List<int>> fetchPrices() async => List.of(_prices);

  void addPrice(int price) {
    _prices.add(price);
  }
}

String formatPrice(int price) => '$price円';
