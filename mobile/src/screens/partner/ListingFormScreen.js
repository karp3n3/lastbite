import React, { useState } from 'react';
import { Alert, Text, View } from 'react-native';

import { Api } from '../../api';
import { money, parseHHMM } from '../../format';
import { space } from '../../theme';
import { Button, Chips, ErrorBox, Form, Input, styles } from '../../ui';

function atDay(dayOffset, [h, m]) {
  const d = new Date();
  d.setDate(d.getDate() + dayOffset);
  d.setHours(h, m, 0, 0);
  return d;
}

export default function ListingFormScreen({ route, navigation }) {
  const venues = (route.params?.venues || []).filter((v) => v.status !== 'rejected');
  const [venueId, setVenueId] = useState(venues[0]?.id);
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [originalPrice, setOriginalPrice] = useState('');
  const [price, setPrice] = useState('');
  const [quantity, setQuantity] = useState('3');
  const [day, setDay] = useState(0);
  const [from, setFrom] = useState('19:00');
  const [to, setTo] = useState('21:00');
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const op = parseInt(originalPrice, 10);
  const p = parseInt(price, 10);
  const discount = op > 0 && p > 0 && p <= op ? Math.round(100 * (1 - p / op)) : null;

  async function save() {
    const q = parseInt(quantity, 10);
    const start = parseHHMM(from);
    const end = parseHHMM(to);
    if (!venueId) return setError('Выберите заведение');
    if (title.trim().length < 2) return setError('Укажите название бокса');
    if (!(op > 0)) return setError('Укажите обычную цену');
    if (!(p > 0)) return setError('Укажите цену со скидкой');
    if (p > op) return setError('Цена со скидкой должна быть ниже обычной');
    if (!(q >= 1 && q <= 100)) return setError('Количество — от 1 до 100');
    if (!start || !end) return setError('Время в формате ЧЧ:ММ, например 19:30');
    const startDate = atDay(day, start);
    const endDate = atDay(day, end);
    if (endDate <= startDate) return setError('Окончание выдачи должно быть позже начала');
    if (endDate <= new Date()) return setError('Это время уже прошло — выберите «Завтра» или позже');

    setBusy(true);
    setError(null);
    try {
      await Api.createListing({
        venue_id: venueId,
        title: title.trim(),
        description: description.trim() || null,
        original_price: op,
        price: p,
        quantity: q,
        pickup_start: startDate.toISOString(),
        pickup_end: endDate.toISOString(),
      });
      const venue = venues.find((v) => v.id === venueId);
      if (venue?.status === 'pending') {
        Alert.alert('Бокс сохранён', 'Он появится на витрине после одобрения заведения.');
      }
      navigation.goBack();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Form>
      <ErrorBox message={error} />
      {venues.length > 1 ? (
        <>
          <Text style={styles.label}>Заведение</Text>
          <Chips value={venueId} onChange={setVenueId} options={venues.map((v) => ({ value: v.id, label: v.name }))} />
        </>
      ) : null}
      <Input label="Название бокса" value={title} onChangeText={setTitle} placeholder="Бокс выпечки" />
      <Input label="Что внутри (примерно)" value={description} onChangeText={setDescription} multiline placeholder="Круассаны, булочки, десерт дня" />
      <View style={{ flexDirection: 'row', gap: space(3) }}>
        <Input style={{ flex: 1 }} label="Обычная цена, ₸" value={originalPrice} onChangeText={setOriginalPrice} keyboardType="number-pad" placeholder="4000" />
        <Input style={{ flex: 1 }} label="Со скидкой, ₸" value={price} onChangeText={setPrice} keyboardType="number-pad" placeholder="1500" />
      </View>
      {discount !== null ? (
        <Text style={[styles.muted, { marginTop: -space(2), marginBottom: space(4) }]}>
          Скидка {discount}% · покупатель платит {money(p)}
        </Text>
      ) : null}
      <Input label="Сколько боксов" value={quantity} onChangeText={setQuantity} keyboardType="number-pad" />

      <Text style={styles.label}>Когда забирать</Text>
      <Chips value={day} onChange={setDay} options={[{ value: 0, label: 'Сегодня' }, { value: 1, label: 'Завтра' }]} />
      <View style={{ flexDirection: 'row', gap: space(3) }}>
        <Input style={{ flex: 1 }} label="С" value={from} onChangeText={setFrom} keyboardType="numbers-and-punctuation" placeholder="19:00" />
        <Input style={{ flex: 1 }} label="До" value={to} onChangeText={setTo} keyboardType="numbers-and-punctuation" placeholder="21:00" />
      </View>

      <Button title="Опубликовать" onPress={save} loading={busy} />
    </Form>
  );
}
