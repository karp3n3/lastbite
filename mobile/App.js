import { Ionicons } from '@expo/vector-icons';
import { createBottomTabNavigator } from '@react-navigation/bottom-tabs';
import { DefaultTheme, NavigationContainer } from '@react-navigation/native';
import { createNativeStackNavigator } from '@react-navigation/native-stack';
import { StatusBar } from 'expo-status-bar';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { AuthProvider, useAuth } from './src/auth';
import AdminScreen from './src/screens/AdminScreen';
import LoginScreen from './src/screens/auth/LoginScreen';
import RegisterScreen from './src/screens/auth/RegisterScreen';
import BookingScreen from './src/screens/customer/BookingScreen';
import BookingsScreen from './src/screens/customer/BookingsScreen';
import FavoritesScreen from './src/screens/customer/FavoritesScreen';
import FeedScreen from './src/screens/customer/FeedScreen';
import ListingScreen from './src/screens/customer/ListingScreen';
import ListingFormScreen from './src/screens/partner/ListingFormScreen';
import PartnerHomeScreen from './src/screens/partner/PartnerHomeScreen';
import RedeemScreen from './src/screens/partner/RedeemScreen';
import VenueFormScreen from './src/screens/partner/VenueFormScreen';
import ProfileScreen from './src/screens/ProfileScreen';
import { colors } from './src/theme';
import { Loading } from './src/ui';

const Stack = createNativeStackNavigator();
const Tab = createBottomTabNavigator();

const navTheme = {
  ...DefaultTheme,
  colors: { ...DefaultTheme.colors, background: colors.bg, primary: colors.primary, card: colors.card, text: colors.text, border: colors.border },
};

const headerOptions = {
  headerStyle: { backgroundColor: colors.bg },
  headerShadowVisible: false,
  headerTintColor: colors.text,
  headerTitleStyle: { fontWeight: '700' },
  headerBackTitle: 'Назад',
};

function tabIcon(name) {
  return ({ color, size, focused }) => <Ionicons name={focused ? name : `${name}-outline`} size={size} color={color} />;
}

const tabOptions = {
  ...headerOptions,
  tabBarActiveTintColor: colors.primary,
  tabBarInactiveTintColor: colors.muted,
  tabBarStyle: { backgroundColor: colors.card, borderTopColor: colors.border },
};

function CustomerTabs() {
  return (
    <Tab.Navigator screenOptions={tabOptions}>
      <Tab.Screen name="Feed" component={FeedScreen} options={{ title: 'Витрина', tabBarIcon: tabIcon('bag-handle') }} />
      <Tab.Screen name="Bookings" component={BookingsScreen} options={{ title: 'Мои брони', tabBarIcon: tabIcon('receipt') }} />
      <Tab.Screen name="Favorites" component={FavoritesScreen} options={{ title: 'Избранное', tabBarIcon: tabIcon('heart') }} />
      <Tab.Screen name="Profile" component={ProfileScreen} options={{ title: 'Профиль', tabBarIcon: tabIcon('person') }} />
    </Tab.Navigator>
  );
}

function PartnerTabs() {
  return (
    <Tab.Navigator screenOptions={tabOptions}>
      <Tab.Screen name="PartnerHome" component={PartnerHomeScreen} options={{ title: 'Мои боксы', tabBarIcon: tabIcon('cube') }} />
      <Tab.Screen name="Redeem" component={RedeemScreen} options={{ title: 'Выдача', tabBarIcon: tabIcon('checkmark-circle') }} />
      <Tab.Screen name="Profile" component={ProfileScreen} options={{ title: 'Профиль', tabBarIcon: tabIcon('person') }} />
    </Tab.Navigator>
  );
}

function Root() {
  const { user, ready } = useAuth();
  if (!ready) return <Loading />;

  return (
    <Stack.Navigator screenOptions={headerOptions}>
      {!user ? (
        <>
          <Stack.Screen name="Login" component={LoginScreen} options={{ headerShown: false }} />
          <Stack.Screen name="Register" component={RegisterScreen} options={{ title: 'Регистрация' }} />
        </>
      ) : user.role === 'partner' ? (
        <>
          <Stack.Screen name="Tabs" component={PartnerTabs} options={{ headerShown: false }} />
          <Stack.Screen name="VenueForm" component={VenueFormScreen} options={{ title: 'Заведение' }} />
          <Stack.Screen name="ListingForm" component={ListingFormScreen} options={{ title: 'Новый бокс' }} />
          <Stack.Screen name="Admin" component={AdminScreen} options={{ title: 'Модерация' }} />
        </>
      ) : (
        <>
          <Stack.Screen name="Tabs" component={CustomerTabs} options={{ headerShown: false }} />
          <Stack.Screen name="Listing" component={ListingScreen} options={{ title: 'Бокс' }} />
          <Stack.Screen name="Booking" component={BookingScreen} options={{ title: 'Бронь' }} />
          <Stack.Screen name="Admin" component={AdminScreen} options={{ title: 'Модерация' }} />
        </>
      )}
    </Stack.Navigator>
  );
}

export default function App() {
  return (
    <SafeAreaProvider>
      <AuthProvider>
        <NavigationContainer theme={navTheme}>
          <StatusBar style="dark" />
          <Root />
        </NavigationContainer>
      </AuthProvider>
    </SafeAreaProvider>
  );
}
