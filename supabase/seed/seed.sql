insert into public.product_catalog (id, name, category, price_cny, skin_types, scenarios, tags)
values
  ('base-001', '轻薄持妆粉底液', 'base', 168, array['oily','combination','normal'], array['daily_work','interview','formal'], array['soft-matte','long-wear','commute']),
  ('base-002', '保湿光泽气垫', 'base', 129, array['dry','sensitive','normal'], array['date','travel','daily_work'], array['hydrating','low-coverage','fresh']),
  ('lip-001', '低饱和豆沙唇釉', 'lip', 89, array['dry','oily','combination','sensitive','normal'], array['daily_work','interview','date'], array['muted','beginner','soft']),
  ('eye-001', '灰棕基础眼影盘', 'eye', 159, array['dry','oily','combination','sensitive','normal'], array['daily_work','interview','formal'], array['structure','neutral','office']),
  ('blush-001', '透明感杏粉腮红', 'cheek', 76, array['dry','combination','normal','sensitive'], array['date','travel','daily_work'], array['clear','soft','fresh']),
  ('fix-001', '控油定妆喷雾', 'setting', 119, array['oily','combination'], array['travel','formal','daily_work'], array['long-wear','oil-control'])
on conflict (id) do update set
  name = excluded.name,
  category = excluded.category,
  price_cny = excluded.price_cny,
  skin_types = excluded.skin_types,
  scenarios = excluded.scenarios,
  tags = excluded.tags;

insert into public.style_references (id, title, body, tags, citation)
values
  ('ref-soft-commute', '清透通勤路径', '降低色彩噪音，把注意力集中在肤色均匀、眉眼清晰和唇色气色上。', array['daily_work','interview','soft','beginner','muted'], 'MIRA seed: office-soft-01'),
  ('ref-clear-date', '透明气色路径', '用更轻的底妆和更明确的颊唇色制造亲和力，避免厚重修饰。', array['date','travel','clear','fresh','dry'], 'MIRA seed: fresh-date-02'),
  ('ref-defined-formal', '利落正式路径', '通过眉峰、眼线尾部和哑光底妆建立边界感，适合高信息密度场景。', array['formal','interview','structure','high','office'], 'MIRA seed: formal-defined-03'),
  ('ref-soft-mature', '柔和成熟路径', '减少可爱感元素，保留柔和边缘和稳定色相，显得可信但不强势。', array['mature','balanced','muted','formal','daily_work'], 'MIRA seed: mature-soft-04')
on conflict (id) do update set
  title = excluded.title,
  body = excluded.body,
  tags = excluded.tags,
  citation = excluded.citation;

