# Colombia microdata: what to search for, where, and why

**Status:** research playbook · 31 October 2026  
**For:** Work4Progress Colombia decision-support prototype  
**Purpose:** replace the synthetic employment spine with real Colombian data, starting with one cohort, one cost ledger, and one explicit effect table.

> **Short answer.** Colombia has unusually good *national* microdata and *administrative* data, but almost no public dataset measures *this programme's* 12-month paid-work transition. The realistic strategy is:
>
> 1. use **ELCO / ELCA** and **GEIH** to understand transitions, build a comparable baseline, and borrow plausible rates;
> 2. use **SECOP II**, **SIIF/BPIN**, and the programme's own ledgers for costs;
> 3. collect the programme cohort yourself — that is the only source for the actual outcome;
> 4. use **ECP**, **LAPOP**, **Latinobarómetro**, and **ELCA/ELCO** for the separate opinion track.
>
> Do not expect a ready-made dataset that answers “which package causes how many jobs?” It does not exist publicly, and no amount of searching will produce it.

---

## 1 · What the tool needs, in one table

| Data need | Unit | Best public source | Fallback | What it can actually answer |
|---|---|---|---|---|
| 12-month paid-work transition | person | **ELCO 2019/2022**, **ELCA 2010/2013/2016** | GEIH repeated cross-sections; programme cohort | Transition rates and attrition patterns, not your programme's effect |
| Baseline eligibility / covariates | person, household | **GEIH**, **ELCO/ELCA**, **SISBEN IV** | programme intake forms | Who is likely to be out of paid work at entry |
| Employment quality | person | **GEIH** (occupation, contract, hours, income, social security), **ELCO/ELCA** | programme follow-up | Formality, earnings, hours, retention |
| Cost ledger | contract, line item | **SECOP II**, **SECOP Integrado**, **SIIF/BPIN** | programme finance office | Cost benchmarks and actual programme spend |
| Counterfactual / effect size | group | **DNP Sinergia evaluations**, academic papers | constructed comparison group | Whether similar programmes worked elsewhere |
| Care / time burden | person, household | **ENUT**, **ELCO/ELCA** | programme survey module | Care constraints on women's participation |
| Trust / opinions | person, actor | **ECP**, **LAPOP**, **Latinobarómetro**, **WVS** | programme panel | Attitudes, not document discourse |
| Firms / microenterprises | firm | **EMICRON**, **RUES**, **Confecámaras** | programme records | Business survival, sales, employment |
| Territorial context | municipality | **TerriData**, **DANE geoportal**, **SISBEN** | municipal development plans | Population, poverty, informality, services |
| Migration context | person, municipality | **Migración Colombia**, **RUMV** | local partners | Venezuelan migration pressure, not employment outcomes |

---

## 2 · Source hierarchy

### Tier 1 — start here

| Source | What it is | Why it matters for this tool | Access |
|---|---|---|---|
| **ELCO — Encuesta Longitudinal de Colombia** | DANE longitudinal survey, 2019 and 2022; merges the former **ELPS** (2012 baseline) and **ELCA** (2010, 2013, 2016) | The closest thing Colombia has to a national baseline/endline panel with employment, education, health, household shocks, social capital, and migration | Public anonymised microdata via DANE ANDA |
| **ELCA — Encuesta Longitudinal Colombiana** | Universidad de los Andes / CEDE; ~10,000 households, rural and urban, waves 2010/2013/2016 | Rural panel with employment history, social capital, expectations, migration, shocks; useful for Urabá-like contexts | Public via Uniandes DataHub and DANE metadata |
| **GEIH — Gran Encuesta Integrada de Hogares** | DANE monthly labour-market survey; ~315,000 households/year | The reference for employment definitions, informality, earnings, hours, social security; large sample | Public anonymised microdata via DANE ANDA |
| **EMICRON — Encuesta de Micronegocios** | DANE micro-business survey, annual/quarterly | Owners of microenterprises: sales, costs, employment, finance, digital, formality | Public anonymised microdata |
| **SECOP II / SECOP Integrado** | Colombia Compra Eficiente open contracting data | Contract-level cost benchmarks by municipality and object; filter for training, entrepreneurship, employment services | Open data + Socrata API |
| **SISBEN IV** | DNP household targeting system | Baseline vulnerability, household composition, spatial targeting | Anonymised samples via DNP ANDA; aggregate via TerriData |
| **ECP — Encuesta de Cultura Política** | DANE | Trust in institutions, participation, social capital, democracy; 2023 includes a rural/campesino module | Public microdata via DANE ANDA |
| **ENUT — Encuesta Nacional de Uso del Tiempo** | DANE | Unpaid care and time use, by sex; the empirical anchor for the care-burden link | Public microdata via DANE ANDA |
| **TerriData** | DNP municipal statistics | Population, poverty, fiscal performance, services, municipal context for Necoclí/Turbo/Apartadó etc. | Open portal |

### Tier 2 — request or restricted access

| Source | What it gives | How to ask |
|---|---|---|
| **PILA / RUAF / UGPP** | Formal employment spells, contributions, social-security affiliation | Request through DANE/UGPP/MinTrabajo; aggregate extracts may be available; requires legal basis and data-sharing agreement |
| **DPS programme registries** | Beneficiaries of Más Familias en Acción, Jóvenes en Acción, Ingreso Solidario, Colombia Mayor | Request to DPS; use only with authorisation and anonymisation |
| **SENA / Fondo Emprender** | Training enrolment, certification, entrepreneurship loans/grants | Request to SENA; look for published evaluations and aggregate datasets first |
| **Servicio Público de Empleo** | Job seekers, vacancies, placements | Request to the Unidad del Servicio Público de Empleo; some municipal open data (e.g. Medellín) |
| **Cámara de Comercio de Urabá / Confecámaras / RUES** | Firm registration, survival, sector, location | Public RUES search; aggregate requests to the chamber |
| **Superintendencia de Sociedades** | Financial statements of supervised firms | Public filings; not representative of microenterprises |
| **DIAN** | Tax registration, sales, formalisation | Restricted; use aggregate or request with legal basis |
| **Banco de la República / Banca de las Oportunidades / FINAGRO** | Credit, financial inclusion, agricultural finance | Public reports and some microdata; request for loan-level |
| **Migración Colombia / RUMV** | Venezuelan migration, permits, flows | Public statistics; not linked to employment outcomes |
| **ICBF** | Childcare, early childhood, care supply | Public programme data; request for local coverage |

### Tier 3 — opinions and comparative context

| Source | What it measures | Caveat |
|---|---|---|
| **LAPOP / AmericasBarometer** | Trust, participation, democracy, corruption | National samples; not municipal panel |
| **Latinobarómetro** | Trust, institutions, democracy | National cross-section |
| **World Values Survey** | Values, trust, work norms | Infrequent waves |
| **OECD Trust Survey** | Trust in institutions and public services | National; 2024 Colombia note exists |
| **IPUMS International** | Harmonised Colombian censuses | Great for baseline covariates; no programme outcomes |
| **World Bank Microdata Library** | Mirror of DANE and other surveys | Useful for discovery and citation |
| **ILOSTAT / CEPALSTAT** | International labour aggregates | Benchmarks only, not microdata |

---

## 3 · Copy-paste search blocks

### 3.1 DANE microdata catalogue (`microdatos.dane.gov.co`)

Use the catalogue search and the data dictionary, not Google alone.

```text
Gran Encuesta Integrada de Hogares
GEIH
Encuesta Longitudinal de Colombia
ELCO
Encuesta Longitudinal Colombiana
ELCA
Encuesta Longitudinal de Protección Social
ELPS
Encuesta de Micronegocios
EMICRON
Encuesta de Cultura Política
ECP
Encuesta Nacional de Uso del Tiempo
ENUT
Encuesta de Calidad de Vida
ECV
Censo Nacional de Población y Vivienda 2018
CNPV
```

Add these filters/terms to find the right files:

```text
microdatos anonimizados
diccionario de datos
ficha metodológica
factores de expansión
muestra
panel
seguimiento
atrición
módulo de empleo
módulo de ingresos
módulo de capital social
```

### 3.2 DANE thematic pages

```text
site:dane.gov.co "mercado laboral" "GEIH" "microdatos"
site:dane.gov.co "empleo y desempleo" "ficha metodológica"
site:dane.gov.co "micronegocios" "EMICRON"
site:dane.gov.co "cultura política" "confianza"
site:dane.gov.co "uso del tiempo" "trabajo no remunerado"
site:dane.gov.co "calidad de vida" "ECV"
site:dane.gov.co "censos" "CNPV 2018"
```

### 3.3 `datos.gov.co` (Socrata open data)

```text
SECOP II Contratos Electrónicos
SECOP II Ejecución Contratos
SECOP II Procesos de Contratación
SECOP Integrado
Contratos públicos Urabá
Contratación Necoclí
Fondo Emprender
Jóvenes en Acción
Más Familias en Acción
Servicio Público de Empleo
Colocaciones
Demandantes de empleo
Vacantes de empleo
SISBEN IV
TerriData
Medición del Desempeño Municipal
```

### 3.4 SECOP II API: the exact filters

The main contracts dataset is **`jbjy-vk9h`** on `datos.gov.co`. The Socrata API accepts SoQL. Start with a narrow municipality/object query, then widen.

```text
https://www.datos.gov.co/resource/jbjy-vk9h.json?$limit=50
```

Useful fields (verify exact names in the current dictionary):

```text
nombre_entidad
nit_entidad
departamento
ciudad
valor_del_contrato
fecha_de_firma
fecha_de_inicio
fecha_de_fin
objeto_del_contrato
tipo_de_contrato
modalidad_de_contratacion
estado_del_contrato
proveedor_adjudicado
documento_proveedor
```

Search terms for **contract objects** in Urabá and the relevant sectors:

```text
"fortalecimiento empresarial"
"emprendimiento"
"empleabilidad"
"formación para el trabajo"
"capacitación laboral"
"capital semilla"
"encadenamiento productivo"
"turismo comunitario"
"cacao"
"banano"
"plátano"
"mujeres rurales"
"jóvenes"
"economía popular"
"unidades productivas"
"Necoclí"
"Turbo"
"Apartadó"
"Carepa"
"Chigorodó"
"San Pedro de Urabá"
"Arboletes"
"Mutatá"
"Murindó"
"Vigía del Fuerte"
"Urabá"
```

### 3.5 DNP / TerriData / Sinergia

```text
site:terridata.dnp.gov.co Necoclí
site:terridata.dnp.gov.co Turbo
site:terridata.dnp.gov.co Apartadó
site:terridata.dnp.gov.co "Urabá"
site:sinergia.dnp.gov.co evaluación de impacto empleo
site:sinergia.dnp.gov.co evaluación de impacto emprendimiento
site:sinergia.dnp.gov.co "empleabilidad"
site:sinergia.dnp.gov.co "Fábricas de Productividad"
site:sinergia.dnp.gov.co "Jóvenes en Acción"
site:dnp.gov.co "costo por empleo"
site:dnp.gov.co "evaluación de impacto" "mercado laboral"
```

### 3.6 ELCA / ELCO / Uniandes

```text
site:encuestalongitudinal.uniandes.edu.co ELCA
site:datahub.uniandes.edu.co ELCA
site:datoscede.uniandes.edu.co ELCA
site:microdatos.dane.gov.co ELCO
"Encuesta Longitudinal de Colombia" 2022
"Encuesta Longitudinal de Protección Social" 2012
"ELCA" "mercado laboral" "migración"
"ELCO" "empleo" "panel"
```

### 3.7 Opinion and trust sources

```text
LAPOP Colombia 2023 trust institutions
AmericasBarometer Colombia employment
Latinobarómetro Colombia confianza
World Values Survey Colombia trust
OECD Trust Survey Colombia 2024
DANE Encuesta de Cultura Política 2023 capital social
DANE ECSC confianza instituciones
Encuesta Nacional de Juventud Colombia
Observatorio de la Democracia Uniandes
```

### 3.8 General web / Google Scholar

```text
("paid work" OR "employment transition") AND Colombia AND ("12 months" OR "one year")
"transición laboral" Colombia "12 meses"
"transición al empleo" Colombia jóvenes
"trayectoria laboral" Colombia panel
"empleo formal" "panel" Colombia
"informalidad laboral" Colombia "GEIH"
"brecha de género" "empleo" Colombia Urabá
"economía del cuidado" Colombia empleo femenino
"jóvenes niní" Colombia
"empleabilidad" "evaluación de impacto" Colombia
"costo por empleo" Colombia
"costo por beneficiario" Colombia
"retorno al trabajo" Colombia
"turismo comunitario" Urabá evaluación
"cacao" Urabá productividad
"banano" Urabá empleo
"plátano" Urabá empleo
"microempresas" Urabá
"RUES" "Urabá" empresas
"PILA" "cotizantes" Urabá
```

---

## 4 · English → Spanish glossary

This is the vocabulary that will actually unlock the Colombian catalogues. Search in Spanish first; English papers often use different labels.

### 4.1 Measurement and evaluation

| English | Spanish to search |
|---|---|
| baseline | línea base / línea de base |
| endline / follow-up | línea final / seguimiento / medición de seguimiento |
| panel / wave | panel / ola / ronda |
| cohort | cohorte |
| treatment group | grupo de tratamiento / grupo intervenido |
| control group | grupo de control / grupo de comparación |
| counterfactual | contrafactual / contrafactual |
| impact evaluation | evaluación de impacto |
| randomized evaluation | evaluación aleatoria / experimento aleatorio |
| matching | emparejamiento / pareamiento |
| propensity score | puntaje de propensión |
| difference-in-differences | diferencias en diferencias / doble diferencia |
| event study | estudio de evento |
| instrumental variables | variables instrumentales |
| regression discontinuity | regresión discontinua |
| synthetic control | control sintético |
| average treatment effect | efecto promedio del tratamiento |
| intention-to-treat | intención de tratar |
| attrition | atrición / pérdida de seguimiento |
| non-response | no respuesta |
| missing data | datos faltantes / valores perdidos |
| imputation | imputación |
| weighting | ponderación / factores de expansión |
| sampling frame | marco muestral |
| representativeness | representatividad |
| statistical power | poder estadístico |
| minimum detectable effect | efecto mínimo detectable |
| pre-registration | pre-registro |
| pre-analysis plan | plan de análisis preespecificado |
| informed consent | consentimiento informado |
| ethics committee | comité de ética |
| data protection | protección de datos |
| anonymisation | anonimización |
| pseudonymisation | seudonimización |
| record linkage | enlace de registros / vinculación de bases |
| unique identifier | identificador único |
| data dictionary | diccionario de datos |
| metadata | metadatos |
| microdata | microdatos |
| open data | datos abiertos |

### 4.2 Labour market and employment

| English | Spanish to search |
|---|---|
| labour market | mercado laboral |
| labour force | fuerza de trabajo / población económicamente activa (PEA) |
| employed | ocupado |
| unemployed | desocupado |
| out of the labour force | inactivo / fuera de la fuerza de trabajo |
| employment rate | tasa de ocupación (TO) |
| unemployment rate | tasa de desempleo (TD) |
| participation rate | tasa global de participación (TGP) |
| underemployment | subempleo |
| informality | informalidad |
| formal employment | empleo formal |
| paid work | trabajo remunerado / empleo remunerado |
| self-employment | trabajo por cuenta propia |
| wage employment | empleo asalariado |
| employer | patrón / empleador |
| unpaid family worker | trabajador familiar sin remuneración |
| domestic worker | trabajador doméstico |
| day labourer | jornalero |
| occupation | ocupación / oficio |
| sector | rama de actividad / sector |
| position in employment | posición ocupacional |
| contract | contrato |
| written contract | contrato escrito |
| indefinite contract | contrato indefinido |
| fixed-term contract | contrato a término fijo |
| hours worked | horas trabajadas |
| monthly income | ingreso mensual / ingreso laboral |
| wage | salario / sueldo |
| minimum wage | salario mínimo |
| social security | seguridad social |
| health affiliation | afiliación a salud |
| pension contribution | cotización a pensión |
| severance | cesantías |
| job search | búsqueda de empleo |
| duration of unemployment | duración del desempleo |
| previous job | empleo anterior |
| job loss | pérdida del empleo |
| retention | retención |
| job quality | calidad del empleo |
| decent work | trabajo decente |
| labour transition | transición laboral |
| school-to-work transition | transición escuela-trabajo |
| employment trajectory | trayectoria laboral |
| occupational mobility | movilidad ocupacional |
| youth | jóvenes / juventud |
| NEET | niní (ni estudia ni trabaja) |
| gender gap | brecha de género |
| unpaid care work | trabajo no remunerado de cuidados |
| care burden | carga de cuidado |
| time use | uso del tiempo |
| double burden | doble carga |
| rural | rural / rural disperso |
| municipality | municipio |
| department | departamento |
| village / hamlet | corregimiento / vereda |

### 4.3 Cost, finance, and contracts

| English | Spanish to search |
|---|---|
| cost | costo |
| unit cost | costo unitario |
| cost per beneficiary | costo por beneficiario |
| cost per job | costo por empleo / costo por puesto de trabajo |
| budget | presupuesto |
| public budget | presupuesto público |
| execution | ejecución presupuestal |
| disbursement | desembolso / giro |
| commitment | compromiso |
| grant | subvención / donación / aporte |
| investment | inversión |
| principal | capital / monto principal |
| repayment | reembolso / pago |
| loan | crédito / préstamo |
| guarantee | garantía |
| in-kind | en especie |
| participant time | tiempo de los participantes |
| ledger | libro mayor / registro contable |
| line item | rubro / línea de costo |
| contract | contrato |
| tender | licitación |
| provider | proveedor |
| purchaser | contratante |
| object of the contract | objeto del contrato |
| contract value | valor del contrato |
| additional amount | adición |
| budget line | línea presupuestal |
| investment project | proyecto de inversión |
| BPIN | Banco de Programas y Proyectos de Inversión Nacional |
| SUIFP | Sistema Unificado de Inversión Pública |
| MGA | Metodología General Ajustada |
| royalties | regalías / Sistema General de Regalías (SGR) |
| evaluation | evaluación |
| cost-effectiveness | costo-efectividad |
| return on investment | retorno de la inversión |
| value for money | valor por dinero |

### 4.4 Data structure and quality

| English | Spanish to search |
|---|---|
| dataset | conjunto de datos / base de datos |
| record | registro |
| observation | observación |
| variable | variable |
| codebook | libro de códigos |
| questionnaire | cuestionario |
| module | módulo |
| household | hogar |
| person | persona |
| dwelling | vivienda |
| unique ID | identificador único |
| household ID | identificador de hogar |
| person ID | identificador de persona |
| expansion factor | factor de expansión |
| weight | ponderador |
| stratum | estrato |
| cluster | conglomerado |
| primary sampling unit | unidad primaria de muestreo (UPM) |
| coverage | cobertura |
| consistency | consistencia |
| validation | validación |
| quality flag | marca de calidad |
| outlier | valor atípico |
| duplicate | duplicado |
| date of interview | fecha de entrevista |
| reference period | período de referencia |
| geographic code | código de municipio / DIVIPOLA |
| urban/rural | cabecera / centro poblado / rural disperso |
| panel identifier | identificador de panel |
| wave | ola |

### 4.5 Opinions, trust, and social capital

| English | Spanish to search |
|---|---|
| opinion | opinión |
| perception | percepción |
| attitude | actitud |
| trust | confianza |
| interpersonal trust | confianza interpersonal |
| institutional trust | confianza institucional |
| social capital | capital social |
| social cohesion | cohesión social |
| participation | participación |
| community participation | participación comunitaria |
| civic participation | participación ciudadana |
| voice | voz |
| agency | agencia |
| self-efficacy | autoeficacia |
| empowerment | empoderamiento |
| legitimacy | legitimidad |
| satisfaction | satisfacción |
| wellbeing | bienestar |
| subjective wellbeing | bienestar subjetivo |
| life satisfaction | satisfacción con la vida |
| security | seguridad |
| victimisation | victimización |
| corruption | corrupción |
| democracy | democracia |
| political culture | cultura política |
| survey | encuesta |
| Likert scale | escala de Likert |
| index | índice |

### 4.6 Territory, sector, and institutions

| English | Spanish to search |
|---|---|
| Urabá | Urabá / Urabá antioqueño / Urabá chocoano |
| Necoclí | Necoclí |
| Turbo | Turbo |
| Apartadó | Apartadó |
| Carepa | Carepa |
| Chigorodó | Chigorodó |
| San Pedro de Urabá | San Pedro de Urabá |
| Arboletes | Arboletes |
| Mutatá | Mutatá |
| Murindó | Murindó |
| Vigía del Fuerte | Vigía del Fuerte |
| Antioquia | Antioquia |
| Córdoba | Córdoba |
| Chocó | Chocó |
| banana | banano |
| plantain | plátano |
| cocoa | cacao |
| community tourism | turismo comunitario |
| fishing | pesca |
| livestock | ganadería |
| family farming | agricultura familiar / economía campesina |
| popular economy | economía popular |
| microenterprise | micronegocio |
| MSME | mipyme |
| productive unit | unidad productiva |
| value chain | cadena de valor |
| market linkage | encadenamiento productivo / comercialización |
| seed capital | capital semilla |
| entrepreneurship | emprendimiento |
| business strengthening | fortalecimiento empresarial |
| employability | empleabilidad |
| labour training | formación para el trabajo |
| certification of competencies | certificación de competencias |
| public employment service | servicio público de empleo |
| job placement | colocación / vinculación laboral |
| DANE | Departamento Administrativo Nacional de Estadística |
| DNP | Departamento Nacional de Planeación |
| DPS | Departamento Administrativo para la Prosperidad Social |
| SENA | Servicio Nacional de Aprendizaje |
| ICBF | Instituto Colombiano de Bienestar Familiar |
| UGPP | Unidad de Gestión Pensional y Parafiscales |
| DIAN | Dirección de Impuestos y Aduanas Nacionales |
| RUES | Registro Único Empresarial y Social |
| PILA | Planilla Integrada de Liquidación de Aportes |
| RUAF | Registro Único de Afiliados |
| SECOP | Sistema Electrónico para la Contratación Pública |
| SIIF | Sistema Integrado de Información Financiera |
| SGR | Sistema General de Regalías |
| PDET | Programas de Desarrollo con Enfoque Territorial |
| ZOMAC | Zonas Más Afectadas por el Conflicto Armado |
| ethnic community | comunidad étnica |
| Afro-Colombian | afrocolombiano |
| Indigenous | indígena |
| victim | víctima |
| migrant | migrante |
| Venezuelan | venezolano |
| permit | permiso / PPT |

---

## 5 · What to look for inside a data dictionary

Do not search only for dataset names. Search for these **variable labels** inside the codebook; they determine whether a source can populate the tool's cohort schema.

### 5.1 Identity and linkage

```text
id_persona
id_hogar
directorio
secuencia_p
consecutivo
orden
identificador
llave
codigo_municipio
divipola
fecha_nacimiento
sexo
edad
```

**Warning:** DANE removes direct identifiers from public microdata. You will usually get a household `directorio` and a person `secuencia_p`, not a cédula. Longitudinal linkage is possible only where the survey publishes a panel ID or where you have authorised access to the original keys.

### 5.2 Employment status and transition

```text
trabajó la semana pasada
trabajó en las últimas cuatro semanas
buscó trabajo
hizo diligencias para conseguir trabajo
disponible para trabajar
ocupado
desocupado
inactivo
fuera de la fuerza de trabajo
actividad principal
empleo anterior
razón por la que no trabajó
tiempo buscando trabajo
```

The tool's outcome is **not** “has a job” in general. It is:

> paid work at the 12-month interview among people who were **not in paid work at support entry**.

So the two variables you must be able to construct are:

```text
in_paid_work_baseline = 0
in_paid_work_12m = 1
```

If a dataset cannot produce both, it cannot populate the cohort file — only the baseline covariates.

### 5.3 Job quality

```text
ocupación
oficio
rama de actividad
CIIU
posición ocupacional
asalariado
cuenta propia
patrón
empleador
trabajador familiar sin remuneración
contrato
contrato escrito
tipo de contrato
horas trabajadas
ingreso laboral
salario
sueldo
seguridad social
afiliación a salud
cotización a pensión
cesantías
riesgos laborales
```

### 5.4 Care and time

```text
uso del tiempo
trabajo no remunerado
trabajo de cuidados
cuidado de niños
cuidado de personas mayores
tareas domésticas
horas de cuidado
responsabilidades de cuidado
```

### 5.5 Programme participation and treatment

```text
participación en programas
beneficiario
usuario
inscrito
atendido
intervención
tratamiento
programa
proyecto
cohorte
fecha de ingreso
fecha de salida
seguimiento
```

### 5.6 Weights and design

```text
factor de expansión
ponderador
peso
estrato
conglomerado
UPM
muestra
dominio
representatividad
```

---

## 6 · The four schemas the tool needs

These are the files the decision model should read. The synthetic versions are stand-ins; the real versions should use the same columns so the model does not need to be rewritten.

### 6.1 Cohort file

**Suggested name:** `financial_layer/data/employment_cohort_<source>.csv`

| Column | Type | Definition | Example |
|---|---|---|---|
| `person_id` | string | Stable unique ID within the cohort; never a cédula in a shared file | `W4P-NEC-0001` |
| `cohort_id` | string | Cohort / intake round | `2027Q1` |
| `package_id` | string | Package or project the person was exposed to; `COMPARISON` if not supported | `A1` |
| `zone` | string | Municipality / corregimiento | `Necoclí` |
| `baseline_date` | date | Date of support entry / baseline interview | `2027-01-15` |
| `endline_date` | date | Date of 12-month follow-up | `2028-01-20` |
| `gender_group` | enum | `women` / `not_women` / `prefer_not_to_say` | `women` |
| `age_at_baseline` | integer | Age in years | `24` |
| `project_youth_group` | enum | `young` / `not_young`; state the age cutoff | `young` |
| `in_paid_work_baseline` | 0/1 | Must be `0` for eligibility | `0` |
| `baseline_work_status` | enum | `unemployed` / `inactive` / `student` / `care_work` / `other` | `unemployed` |
| `followup_completed` | 0/1 | Whether the 12-month interview happened | `1` |
| `in_paid_work_12m` | 0/1/blank | Blank if follow-up missing; never impute as `0` | `1` |
| `work_type_12m` | enum | `employee` / `self_employed` / `employer` / `unpaid_family` / `not_in_paid_work` / `unknown` | `self_employed` |
| `hours_week_12m` | number | Usual weekly hours | `38` |
| `monthly_earnings_cop_12m` | number | Monthly labour income, nominal COP | `1_900_000` |
| `formal_contract_12m` | 0/1/blank | Written contract or formal registration | `0` |
| `social_security_12m` | 0/1/blank | Health/pension contribution | `1` |
| `retained_6m` | 0/1/blank | Still in the same job at 6 months | `1` |
| `arm` | enum | `supported` / `comparison` | `supported` |
| `source` | string | `programme_intake` / `ELCO` / `ELCA` / `GEIH` / other | `programme_intake` |
| `provenance_class` | enum | `source_backed` / `synthetic` / `assumption` | `source_backed` |
| `notes` | string | Data quality flags | `income top-coded` |

**Rules**

- One row per person per cohort.
- `in_paid_work_baseline` must be `0` for everyone in the analysis file.
- `in_paid_work_12m` is blank when `followup_completed = 0`.
- Do not classify missing follow-up as unemployed.
- Keep `package_id` even for the comparison group; use `COMPARISON`.
- Keep the raw intake date and the raw follow-up date; do not round to quarters.

### 6.2 Cost ledger

**Suggested name:** `financial_layer/data/employment_cost_ledger_<source>.csv`

| Column | Type | Definition |
|---|---|---|
| `ledger_id` | string | Ledger / period identifier |
| `package_id` | string | Package or project |
| `project_id` | string | Finance/project code |
| `zone` | string | Municipality / corregimiento |
| `line_id` | string | Unique line |
| `cost_category` | enum | `staff` / `delivery` / `travel` / `access` / `materials` / `administration` / `measurement` / `other` |
| `cost_type` | enum | `grant` / `investment` / `in_kind` / `participant_time` |
| `description` | string | Line description |
| `quantity` | number | Units |
| `unit` | string | `staff_month` / `session` / `trip` / `hour` / `allowance` |
| `unit_cost_cop` | number | Unit cost, nominal COP |
| `amount_cop` | number | Line amount, nominal COP |
| `currency` | string | `COP` |
| `price_year` | integer | Price year |
| `payment_date` | date | Actual or scheduled payment |
| `payment_quarter` | string | `2027Q1` |
| `funder` | string | Who pays |
| `recipient` | string | Who receives |
| `instrument` | enum | `grant` / `loan` / `equity` / `in_kind` / `time` |
| `recoverable` | 0/1 | Whether the principal is expected back |
| `repayment_amount_cop` | number | Actual/expected repayment |
| `provenance_class` | enum | `source_backed` / `synthetic` / `assumption` |
| `source_document` | string | Invoice, contract, ledger page |
| `source_page` | string | Page / line reference |
| `verified` | 0/1 | Finance officer verified |

**Rules**

- Never add `grant` + `investment` + `in_kind` + `participant_time` into one “total cost.”
- Keep `investment` principal and `repayment` separate; show net cost as `grant + principal_not_recovered`.
- Participant time is hours, not money, unless the programme explicitly prices it.
- Every line needs a source document; otherwise mark `assumption`.

### 6.3 Effect table

**Suggested name:** `financial_layer/data/package_employment_effects_<source>.csv`

| Column | Type | Definition |
|---|---|---|
| `package_id` | string | Package |
| `case` | enum | `low` / `base` / `high` |
| `effect_pp` | number | Incremental paid-work transition rate, percentage points |
| `n_supported` | integer | Supported people in the estimate |
| `n_comparison` | integer | Comparison people |
| `method` | enum | `diff_in_proportions` / `regression` / `matching` / `assumption` |
| `evidence_status` | enum | `source_backed` / `synthetic` / `assumption` |
| `source` | string | File / study |
| `notes` | string | Identification caveat |

**Rules**

- The base case should be derived from the cohort, not typed in.
- Low/high are stress cases, not confidence intervals unless you compute them.
- Do not call this a causal effect unless the design supports it.
- If the comparison group is not random, say so in `notes`.

### 6.4 Opinion panel

**Suggested name:** `financial_layer/data/opinion_panel_<source>.csv`

| Column | Type | Definition |
|---|---|---|
| `person_id` | string | Stable ID |
| `wave` | string | `baseline` / `12m` |
| `date` | date | Interview date |
| `zone` | string | Municipality |
| `actor_type` | enum | `participant` / `partner_staff` / `community_leader` / `funder` |
| `exposure` | enum | `supported` / `comparison` / `indirect` |
| `trust_general` | 0–10 | Interpersonal trust |
| `trust_institutions` | 0–10 | Index or separate items |
| `trust_program` | 0–10 | Trust in the programme |
| `participation` | 0/1 | Community participation |
| `agency` | 0–10 | Perceived control / voice |
| `notes` | string | Item wording, reverse coding |

**Rules**

- Sample **actors**, not documents.
- Baseline and follow-up for the same people.
- Record exposure to the funded package.
- Do not use claim counts, issue co-occurrence, or `K` as an opinion outcome.

---

## 7 · What Colombia can and cannot give you

| Question | Can public Colombian data answer it? | Best source | Honest caveat |
|---|---|---|---|
| What is the national paid-work transition rate for people out of work? | Partly | ELCO/ELCA, GEIH | National/regional, not your programme |
| What is the rate for Necoclí? | Weakly | ELCA/ELCO, SISBEN, TerriData | GEIH is not representative at municipality level; small-n |
| What did a similar programme cost per job? | Partly | SECOP II, DNP Sinergia | Benchmark, not your cost |
| What did *this* programme cost? | No | Programme ledger | You must build it |
| Did *this* programme cause the transition? | No | Programme cohort + comparison | You must design and collect it |
| What are participants' opinions? | No | Programme panel | ECP/LAPOP are national cross-sections |
| What is the care burden? | Partly | ENUT, ELCA/ELCO | National/departmental, not municipal |
| How many microenterprises are in Urabá? | Partly | EMICRON, RUES, Confecámaras | Coverage and definitions vary |
| What is the informal employment rate? | Yes, national/departmental | GEIH, EMICRON, PILA | Not your cohort |
| What happened to Venezuelan migrants? | Partly | Migración Colombia, RUMV | Flows, not employment outcomes |

---

## 8 · First ten searches (do these in order)

1. **ELCO 2022 metadata and data dictionary** — `microdatos.dane.gov.co/index.php/catalog/902`. Download the dictionary; identify the person and household IDs, employment module, and panel wave.
2. **ELCO 2019** — `microdatos.dane.gov.co/index.php/catalog/814`. Compare variables and attrition.
3. **ELCA 2010/2013/2016** — `datahub.uniandes.edu.co/dataverse/proyecto_ELCA`. Download the person file; look for `UPersonas` and the labour-history section.
4. **GEIH 2025** — `microdatos.dane.gov.co/index.php/catalog/853`. Download the dictionary for `Ocupados`, `No ocupados`, and `Características generales`.
5. **EMICRON 2025** — `microdatos.dane.gov.co/index.php/catalog/914`. Download `Características del micronegocio`, `Personal ocupado`, `Ventas`, `Inclusión financiera`.
6. **ECP 2023** — DANE political culture page. Download the capital-social annex and microdata; identify trust items.
7. **ENUT 2024–2025** — `microdatos.dane.gov.co/index.php/catalog/729`. Identify care-time variables by sex.
8. **SISBEN IV 2024** — `anda.dnp.gov.co/index.php/catalog/168`. Download the person/household samples; check municipal coverage.
9. **SECOP II** — `datos.gov.co` dataset `jbjy-vk9h`. Filter `ciudad` / `departamento` for Urabá and object terms from §3.4.
10. **DNP Sinergia evaluations** — `sinergia.dnp.gov.co/evaluaciones`. Search for employment, entrepreneurship, youth, and rural programmes; download the evaluation reports and cost tables.

---

## 9 · Source list

### National statistics and microdata

- DANE microdata catalogue (ANDA): <https://microdatos.dane.gov.co/index.php/catalog/central/about>
- DANE labour market: <https://www.dane.gov.co/index.php/estadisticas-por-tema/mercado-laboral/empleo-y-desempleo>
- GEIH 2025: <https://microdatos.dane.gov.co/index.php/catalog/853>
- ELCO 2022: <https://microdatos.dane.gov.co/index.php/catalog/902>
- ELCO 2019: <https://microdatos.dane.gov.co/index.php/catalog/814>
- ELCA 2016: <https://microdatos.dane.gov.co/index.php/catalog/818>
- ELCA 2013: <https://microdatos.dane.gov.co/index.php/catalog/817>
- ELCA DataHub: <https://datahub.uniandes.edu.co/dataverse/proyecto_ELCA>
- EMICRON 2025: <https://microdatos.dane.gov.co/index.php/catalog/914>
- ENUT: <https://microdatos.dane.gov.co/index.php/catalog/729>
- DANE political culture: <https://www.dane.gov.co/index.php/estadisticas-por-tema/cultura/cultura-politica-encuesta>
- DANE geoportal: <https://geoportal.dane.gov.co/>
- DANE geostatistical data centre: <https://cdge.dane.gov.co/>
- DANE popular economy: <https://siep.dane.gov.co/>

### Planning, territory, and evaluation

- DNP: <https://www.dnp.gov.co/>
- TerriData: <https://terridata.dnp.gov.co/>
- DNP ANDA (SISBEN): <https://anda.dnp.gov.co/index.php/catalog/168>
- Sinergia evaluations: <https://sinergia.dnp.gov.co/evaluaciones>
- SISBEN: <https://www.sisben.gov.co/>

### Contracts and finance

- SECOP II contracts: <https://www.datos.gov.co/Estad-sticas-Nacionales/SECOP-II-Contratos-Electr-nicos/jbjy-vk9h>
- SECOP II execution: <https://www.datos.gov.co/Estad-sticas-Nacionales/SECOP-II-Ejecuci-n-Contratos/mfmm-jqmq>
- SECOP II processes: <https://www.datos.gov.co/Estad-sticas-Nacionales/SECOP-II-Procesos-de-Contrataci-n/p6dx-8zbt>
- SECOP Integrado: <https://www.datos.gov.co/Estad-sticas-Nacionales/SECOP-Integrado/rpmr-utcd>
- Colombia Compra Eficiente: <https://www.colombiacompra.gov.co/>
- Datos Abiertos Colombia: <https://www.datos.gov.co/>

### Employment, social protection, and enterprise

- Ministerio del Trabajo: <https://www.mintrabajo.gov.co/>
- Servicio Público de Empleo: <https://www.serviciodeempleo.gov.co/>
- RUAF: <https://ruaf.sispro.gov.co/Inicio.aspx>
- UGPP: <https://www.ugpp.gov.co/>
- SENA: <https://www.sena.edu.co/>
- Fondo Emprender: <https://www.fondoemprender.com/>
- iNNpulsa Colombia: <https://www.innpulsacolombia.com/>
- Bancóldex: <https://www.bancoldex.com/>
- Fondo Nacional de Garantías: <https://www.fng.gov.co/>
- Confecámaras: <https://www.confecamaras.org.co/>
- RUES: <https://www.rues.org.co/>
- Superintendencia de Sociedades: <https://www.supersociedades.gov.co/>
- DIAN: <https://www.dian.gov.co/>
- DPS: <https://www.prosperidadsocial.gov.co/>
- ICBF: <https://www.icbf.gov.co/>
- Migración Colombia: <https://www.migracioncolombia.gov.co/>
- Unidad para las Víctimas: <https://www.unidadvictimas.gov.co/>

### Agriculture and territory

- UPRA: <https://www.upra.gov.co/>
- IGAC: <https://www.igac.gov.co/>
- FINAGRO: <https://www.finagro.com.co/>
- Banco de la República: <https://www.banrep.gov.co/>
- Banca de las Oportunidades: <https://www.bancadelasoportunidades.gov.co/>

### Opinions and comparative data

- LAPOP: <https://www.vanderbilt.edu/lapop/>
- Latinobarómetro: <https://www.latinobarometro.org/>
- World Values Survey: <https://www.worldvaluessurvey.org/>
- OECD Trust Survey Colombia: <https://www.oecd.org/es/publications/encuesta-de-la-ocde-sobre-los-motores-de-la-confianza-2024_85bdcdc0-es/colombia_e356c624-es.html>
- IPUMS International: <https://international.ipums.org/>
- World Bank Microdata Library: <https://microdata.worldbank.org/>
- ILOSTAT: <https://ilostat.ilo.org/>
- CEPALSTAT: <https://statistics.cepal.org/portal/cepalstat/>

---

## 10 · Red flags and quality checks

- **Do not use GEIH municipal estimates for Necoclí.** GEIH is designed for national, departmental, and 13-city estimates; small municipalities are not a reliable domain.
- **Do not treat ELCA/ELCO as your counterfactual.** They are national/regional panels, not a comparison group for your programme.
- **Do not treat claim counts or issue co-occurrence as opinions.** That is document discourse, not attitudes.
- **Do not compare 2020–2021 with other years without a COVID flag.** Labour markets were disrupted.
- **Do not mix nominal and real COP.** Always carry `price_year`; deflate explicitly if needed.
- **Do not add grants, investment principal, in-kind, and participant time into one “cost.”** Keep them separate.
- **Do not classify missing follow-up as unemployed.** Show completeness and bounds.
- **Do not use aggregate job counts as a cohort.** Six KPI rows with job totals are not a baseline/endline panel.
- **Do not use “beneficiaries” counts as unique people** without de-duplication.
- **Do not assume the programme's participants are representative** of the municipality.
- **Do not link administrative data without a legal basis.** Colombia's Law 1581 of 2012 and the DANE statistical reserve rules apply.
- **Do not put cédula numbers in shared files.** Use a salted hash or a study ID.
- **Do not assume a 12-month follow-up is feasible.** Pilot it on one cohort first; measure attrition before scaling.
- **Do not call a difference-in-proportions a causal effect** unless the design identifies it.

---

## 11 · One-page search card

Print this. Use it when you open a new portal.

```text
OUTCOME
  transición laboral 12 meses
  trabajo remunerado 12 meses
  línea base / línea final
  panel / ola / seguimiento
  atrición
  ocupado / desocupado / inactivo

COHORT
  cohorte
  beneficiario
  participante
  fecha de ingreso
  seguimiento
  identificador único
  factor de expansión

COST
  costo unitario
  costo por beneficiario
  costo por empleo
  presupuesto
  ejecución
  desembolso
  contrato
  valor del contrato
  SECOP II
  BPIN
  SGR

EFFECT
  evaluación de impacto
  diferencias en diferencias
  emparejamiento
  puntaje de propensión
  variables instrumentales
  regresión discontinua
  control sintético
  efecto promedio del tratamiento

OPINION
  confianza
  confianza institucional
  capital social
  participación comunitaria
  cultura política
  percepción
  actitud

TERRITORY
  Urabá
  Necoclí
  Turbo
  Apartadó
  Carepa
  Chigorodó
  San Pedro de Urabá
  Arboletes
  Mutatá
  Murindó
  Vigía del Fuerte

SECTOR
  banano
  plátano
  cacao
  turismo comunitario
  economía popular
  micronegocio
  emprendimiento
  fortalecimiento empresarial
  empleabilidad
  formación para el trabajo
```

---

## 12 · What this means for the prototype

The synthetic files currently in `financial_layer/data/` are placeholders. The real replacement path is:

1. **Cohort:** start with one intake round in one zone. Collect baseline and 12-month follow-up for every consenting participant. Use the schema in §6.1. Do not wait for a perfect sample; a small, well-documented cohort is more valuable than a large, ambiguous one.
2. **Cost ledger:** extract one quarter of actual disbursements for the same packages. Use the schema in §6.2. Reconcile to the finance office's ledger, not to the synthetic package totals.
3. **Effect table:** compute the base case from the cohort (supported vs comparison). Use §6.3. Keep low/high as stress cases. Label the design honestly.
4. **Opinion panel:** run a separate baseline/endline with the same people, or a nested module. Use §6.4. Do not merge it into the employment objective until it is measured.
5. **Decision object:** replace `synthetic` provenance with `source_backed` only when the file, source document, and verification flag exist. Until then, keep the label.

The point of the exercise is not to find a ready-made Colombian dataset that answers the question. It is to use the good national data to **calibrate, benchmark, and bound** the programme's own measurement — and to collect the one cohort and one ledger that only the programme can produce.

---

## 13 · Downloaded and benchmarked — status at 1 November 2026

The search layer is now on disk under `raw/colombia_search/`. It is **not**
linked to W4P participants and is **not** programme evidence. It supports
calibration, a sampling frame, and order-of-magnitude cost checks.

### 13.1 What is ready

| Input | File | What it is | What it can support |
|---|---|---|---|
| SISBEN IV 2022 person sample, 10 Urabá municipalities | `raw/colombia_search/uraba/sisben_personas_uraba.csv` | 60,534 sampled persons; 423,825 weighted people using `fex` | Sampling frame and baseline vulnerability context, not W4P participants |
| SISBEN A+B priority population | `raw/colombia_search/benchmarks/sisben_eligible_population.csv` | 47,110 sampled (77.8%) but 302,091 weighted (71.3%) | Priority-population size by municipality and urban/rural zone |
| SECOP II programme matches | `raw/colombia_search/uraba/secop_programme_matches_uraba.csv` | 298 matched contracts; 296 with a positive value | Cost ranges from *other* programmes, not W4P spend |
| Cost benchmarks | `raw/colombia_search/benchmarks/secop_cost_benchmarks.csv` | Overall median 37.8M COP; term medians 21.9M–41.9M | Order-of-magnitude stress cases only |
| MDMP territorial context | `raw/colombia_search/uraba/mdmp_uraba.csv` | 200 rows; 10 municipalities × 4 indicators × 2016–2020 | Historical context, not a current outcome |
| DANE municipal population projections | `raw/colombia_search/benchmarks/dane_population_reference.csv` | 10 municipalities × 25 years (2018–2042) × 3 areas; Necoclí 2026: 42,372 total, 26,379 adults 18+ | General-population frame, kept separate from SISBEN; a projection, not a census count |
| DANE catalogue | `raw/colombia_search/dane/` | 28 catalogs and 368 resources indexed; survey microdata not downloaded | Exact download targets and module lists |

**SISBEN headline.** The 10-municipality sample has **60,534 sampled persons**
representing **423,825 weighted people**. The A+B (extreme/moderate poverty)
group is **47,110 sampled rows (77.8%)** but **302,091 weighted people
(71.3%)**. The sample is not self-weighting: 57.0% of rows are rural, but 47.0%
of the weighted population is rural. In Necoclí, 6,749 sampled persons represent
40,695 weighted people; 5,622 A+B rows represent 34,910 weighted people (85.8%).

**DANE population headline.** The PPED municipal series 2018–2042 (131 MB
workbook, not tracked) gives Necoclí **42,372 projected residents in 2026**,
including **26,379 adults 18+ (62.3%)**; **51.0%** of those adults are women.
The extract covers 10 municipalities × 25 years × 3 areas and carries three age
schemes. It is a **projection based on CNPV 2018**, not a census count, and its
model error is not quantified. The page shows it as a separate third frame, never
merged with SISBEN.

**SECOP headline.** 298 contracts match a high-signal term; 296 have a positive
contract value and two zero-value records are excluded from medians. The overall
median is **37,793,698 COP** and the mean is **40,540,157 COP**. **114 contracts
match more than one term**, so term-level counts overlap and are not additive.
After splitting multi-term rows, the term medians are:

| Term | Contracts | Median COP |
|---|---:|---:|
| emprendimiento | 216 | 37,760,000 |
| formación para el trabajo | 79 | 40,422,056 |
| empleabilidad | 72 | 37,571,200 |
| unidades productivas | 26 | 41,474,234 |
| economía popular | 10 | 21,866,651 |
| fortalecimiento empresarial | 5 | 41,956,667 |
| encadenamiento productivo | 3 | 24,860,000 |

By valued contract, Apartadó has 274 (median 37.8M COP), Chigorodó 11 (24.9M),
Carepa 7 (45.0M), San Pedro de Urabá 2 (35.0M) and Turbo 2 (527.9M). Turbo's two
large contracts are outliers; use the median, not the mean.

**What this corrects.** Three things were wrong and are fixed:

1. **Sample rows read as people.** Earlier drafts reported “47,110 eligible
   people”. The 47,110 is a count of **sample rows**, not people; the weighted
   estimate is about 302,000.
2. **Term combinations read as terms.** The 41.2M / 41.5M figures were medians
   of **term combinations** (for example, “emprendimiento; formación para el
   trabajo”), not of each term. The table above splits multi-term rows.
3. **Two SECOP search bugs.** The search queried `ciudad='San Pedro de Urabá'`
   and `ciudad='Vigía del Fuerte'`, but Socrata stores **“San Pedro De Uraba”**
   and **“Vigía Del Fuerte”**; both queries returned zero rows, so those two
   municipalities were silently missing. The search also stopped at 1,000 rows
   per query, truncating the high-count geography queries (Apartadó × “Apartadó”
   alone had 3,013 rows). After both fixes, the consolidated file holds **8,687**
   unique contracts and the two San Pedro de Urabá high-signal contracts
   (**60,000,000** and **9,900,000** COP) are included — both matched on
   `objeto_del_contrato`, not on description text. Bare **“San Pedro”** (770
   rows, mostly Valle del Cauca and Sucre) is deliberately not folded in.

Corrections 1 and 2 are also recorded in `benchmarks_summary.md`; correction 3
in `search_secop2_colombia.py` (`CITY_ALIASES`) and `filter_uraba_data.py`
(`canonical_city`).

### 13.2 What is still not possible

- **No person-level linkage.** DANE microdata are anonymised, SISBEN is
  restricted, and the W4P cohort has its own privacy-safe IDs. Do not attempt to
  re-identify or match individuals across these files.
- **No W4P cost ledger.** SECOP contract values are other programmes' spending.
  They are not `unit_cost_cop` values until scope, duration, co-financing and
  price year are matched and the finance office confirms the mapping.
- **No effect estimate.** None of these files measures W4P's 12-month paid-work
  transition. They cannot support a causal, ROI, cost-effectiveness, optimal
  allocation, or funding claim.
- **No current territorial outcome.** MDMP stops in 2020. Use it as historical
  context only.
- **DANE microdata are not downloaded.** ELCO/GEIH/EMICRON/ENUT require free
  ANDA registration and reCAPTCHA; the catalogue links are indexed in
  `dane_download_guide.md`. The **municipal population projection** workbook is
  downloaded (131 MB, not tracked) and used only as a population denominator.

### 13.3 Assumptions added: none

The benchmark layer adds **no causal, cost, or allocation assumption**:

- **A+B is a definition**, not a causal variable: it means extreme/moderate
  poverty. C and D are excluded from the priority-population count.
- **`fex` weighting is the SISBEN expansion factor.** Weighted figures describe
  the SISBEN-eligible/registered population, not the general population.
- **DANE is a separate frame, not a second SISBEN weight.** The 2026 municipal
  figure is a projection from CNPV 2018, not a census count. It is never merged
  with SISBEN, averaged with it, or used to weight the perception records.
- **SECOP values are descriptive.** Any use as a cost input is an explicit
  analyst mapping, recorded in the cost ledger, not an assumption hidden in a
  benchmark table.
- **The synthetic cohort, ledger and effect table remain synthetic.** Benchmarks
  do not overwrite them.

The guardrail is the same as in §12: calibrate, benchmark and bound; do not
present external data as the programme's own measurement.

### 13.4 What this data enables — runnable checks and prototypes

Each item below is a command that exists in the repository today. Every one is
a **check or a comparison**, never a cost, effect, efficiency, ROI or allocation
claim.

| Command | What it answers | What it cannot answer |
|---|---|---|
| `python test_benchmarks.py` | Do the benchmark numbers on disk still reconcile with the source files (contract counts, term medians after splitting multi-term rows, SISBEN sample vs weighted totals, one row = one person, city spelling, MDMP scope, DANE priority catalogs, DANE population frames)? 11 checks. | Whether any of those numbers are the right number for W4P |
| `python test_perception_analysis.py` | Do the perception record, crosswalk, text-screen and SISBEN/DANE frame contracts still hold? 8 checks. | Whether the 65 records say anything about prevalence |
| `python build_population_reference.py` | Rebuild the 10-municipality DANE extract and QA it (750 municipality-year-area rows; age blocks and sex totals reconcile). | Anything about individual people or projection error |
| `python tools/app_smoke_test.py` | Do all 23 pages still render without exceptions? | Whether the app is correct |
| `python tools/secop_cost_plausibility.py` | Are the synthetic package cost ranges the same order of magnitude as other Urabá programme contracts? Writes `raw/colombia_search/benchmarks/cost_plausibility_check.md`. | What a package should cost, or whether a package is good value |
| `python filter_uraba_data.py --secop-only` | Re-derive the Urabá SECOP subset from the search results without re-downloading SISBEN. | Nothing new — it is a rebuild, not a finding |
| `python build_benchmarks.py` | Regenerate every benchmark table and the human-readable summary. | Nothing new — it is a rebuild, not a finding |
| `python search_secop2_colombia.py` | Re-pull SECOP II for all 10 municipalities × 26 terms (city aliases now handled). | Whether the high-signal term list is the right one |

**Two things worth testing next, both still inside the guardrails:**

1. **A second high-signal pass on `descripcion_del_proceso`.** Today the
   search matches only `objeto_del_contrato`. Some contracts name the programme
   only in the process description. Adding that field would raise recall and
   would change every count above; it needs its own run, its own manifest
   entry and its own note in §13.1, not a silent edit.
2. **A SISBEN labour-market profile for Necoclí.** `per019` (main activity in
   the last month) and `per020` (occupational position) exist in the person
   file and can be weighted with `fex` and split by `per001` (sex) and `per002`
   (age band). This would describe the *registered* population, not participants
   and not a labour-market statistic for Urabá. It needs the SISBEN IV form
   manual for the value labels — the published catalogue gives ranges but not
   category names — so no labels should be guessed into a page.

**What none of this can do.** No person-level linkage to the W4P cohort, no
programme cost, no effect estimate, and no population-representative claim. The
SISBEN and DANE comparisons are descriptive: SISBEN is the registered/eligible
population, DANE is a projection of residents, and neither is the listening
sample's sampling frame.
