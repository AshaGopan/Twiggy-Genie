export interface UserProfile {
  id?: string;
  username?: string;
  email?: string;
  city: string;
  diet: string; // "veg" | "jain" | "eggetarian" | "nonveg"
  allergens: string[];
  budget?: number;
}

export interface CartItem {
  id?: string;
  dish_id?: string;
  cart_item_id?: string;
  name: string;
  price: number;
  quantity: number;
  restaurant_id: string;
  restaurant_name?: string;
  special_instructions?: string;
}

export interface CartState {
  restaurant_id?: string | null;
  restaurant_name?: string | null;
  items: CartItem[];
  item_count: number;
  subtotal: number;
  delivery_fee: number;
  taxes: number;
  total: number;
}

export interface Order {
  id: string;
  user_id: string;
  restaurant_id: string;
  restaurant_name?: string;
  items: any[];
  total: number;
  status: string; // "placed" | "preparing" | "out_for_delivery" | "delivered" | "cancelled"
  delivery_eta_mins?: number;
  created_at?: string;
}

export interface ToolActivity {
  name: string;
  status: "running" | "completed" | "error";
  input?: any;
  output?: any;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant" | "system";
  content: string;
  toolActivities?: ToolActivity[];
  timestamp: string;
}
