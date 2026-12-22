use std::fmt;

pub trait Priced {
    fn price(&self) -> u32;
    fn label(&self) -> String {
        format!("{}円", self.price())
    }
}

#[derive(Debug, Clone)]
pub struct Order<'a> {
    name: &'a str,
    items: Vec<Item>,
}

pub struct Item(u32);

impl<'a> Order<'a> {
    /// 名前だけの注文を作る。
    pub fn new(name: &'a str) -> Self {
        Self { name, items: Vec::new() }
    }

    pub fn add_item(&mut self, item: Item) -> &mut Self {
        self.items.push(item);
        self
    }

    pub async fn place(self, store: &mut Store) -> Result<u32, String> {
        let total = self.price();
        validate_total(total)?;
        store.save_order(self.name, total).await;
        Ok(total)
    }
}

impl<'a> Priced for Order<'a> {
    fn price(&self) -> u32 {
        self.items.iter().map(|item| item.0).sum()
    }
}

impl fmt::Display for Item {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{}", self.0)
    }
}

fn validate_total(total: u32) -> Result<(), String> {
    if total == 0 { return Err("空の注文 {".into()); }
    Ok(())
}

pub struct Store { saved: usize }

impl Store {
    pub async fn save_order(&mut self, name: &str, total: u32) {
        self.saved += 1;
        log_saved(name, total);
    }
}

fn log_saved<T: fmt::Display>(name: T, total: u32)
where
    T: Clone,
{
    println!("{name}: {total}");
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn adds_item() {
        assert_eq!(Order::new("a").price(), 0);
    }
}
