import React, { useLayoutEffect, useState } from 'react';
import { Alert } from 'react-native';

import { Api } from '../../api';
import { Button, ErrorBox, Form, Input } from '../../ui';

export default function VenueFormScreen({ route, navigation }) {
  const existing = route.params?.venue;
  const [name, setName] = useState(existing?.name || '');
  const [address, setAddress] = useState(existing?.address || '');
  const [phone, setPhone] = useState(existing?.phone || '');
  const [description, setDescription] = useState(existing?.description || '');
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  useLayoutEffect(() => {
    navigation.setOptions({ title: existing ? 'Заведение' : 'Новое заведение' });
  }, [navigation, existing]);

  async function save() {
    if (name.trim().length < 2) return setError('Укажите название');
    if (address.trim().length < 3) return setError('Укажите адрес');
    setBusy(true);
    setError(null);
    const data = {
      name: name.trim(),
      address: address.trim(),
      phone: phone.trim() || null,
      description: description.trim() || null,
    };
    try {
      if (existing) {
        await Api.updateVenue(existing.id, data);
        navigation.goBack();
      } else {
        const v = await Api.createVenue(data);
        if (v.status === 'pending') {
          Alert.alert('Заявка отправлена', 'Мы проверим заведение. Боксы можно готовить уже сейчас — они появятся на витрине после одобрения.');
        }
        navigation.goBack();
      }
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Form>
      <ErrorBox message={error} />
      <Input label="Название" value={name} onChangeText={setName} placeholder="Кофейня «Зерно»" />
      <Input label="Адрес" value={address} onChangeText={setAddress} placeholder="Астана, пр. Мангилик Ел, 55" />
      <Input label="Телефон" value={phone} onChangeText={setPhone} keyboardType="phone-pad" placeholder="+7 700 000 00 00" hint="Покупатели смогут позвонить, если опаздывают" />
      <Input label="Описание" value={description} onChangeText={setDescription} multiline placeholder="Что обычно бывает в боксах, как вас найти" />
      <Button title="Сохранить" onPress={save} loading={busy} />
    </Form>
  );
}
