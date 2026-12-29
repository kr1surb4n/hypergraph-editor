/// Something that makes a noise.
trait Animal {
    fn name(&self) -> String;
    fn noise(&self) -> String;
}

struct Dog {
    name: String,
    age: u8,
}

struct Owl {
    name: String,
}

enum Food {
    Meat,
    Seeds(u32),
}

struct Zoo {
    animals: Vec<Box<dyn Animal>>,
    food: Vec<Food>,
}

impl Animal for Dog {
    fn name(&self) -> String {
        self.name.clone()
    }

    fn noise(&self) -> String {
        if self.age < 2 { "yap".to_string() } else { "woof".to_string() }
    }
}

impl Animal for Owl {
    fn name(&self) -> String {
        self.name.clone()
    }

    fn noise(&self) -> String {
        "hoo".to_string()
    }
}

impl Zoo {
    fn new() -> Self {
        Zoo { animals: Vec::new(), food: vec![Food::Meat, Food::Seeds(20)] }
    }

    fn add(&mut self, animal: Box<dyn Animal>) {
        self.animals.push(animal);
    }

    fn portions(&self) -> u32 {
        self.food.iter().map(|one| match one { Food::Meat => 1, Food::Seeds(many) => *many }).sum()
    }
}

fn main() {
    let mut zoo = Zoo::new();
    zoo.add(Box::new(Dog { name: "Rex".to_string(), age: 1 }));
    zoo.add(Box::new(Owl { name: "Ada".to_string() }));
    for animal in &zoo.animals {
        println!("{} says {}", animal.name(), animal.noise());
    }
    println!("{} portions", zoo.portions());
}
